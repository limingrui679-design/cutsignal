"""Check the tilted proposal against integration under the original model."""

import math

import numpy as np
import pytest
from pydantic import ValidationError
from scipy.integrate import quad
from scipy.stats import norm, t

from cutsignal.analysis import cut
from cutsignal.analysis.state_space import ParticleFilterConfig, _guided_update, run_particle_filter


@pytest.mark.parametrize(("residual", "df"), [(0.25, 4.0), (-0.7, 9.0), (5.0, 4.0)])
def test_integrated_likelihood_and_conditional_moments(residual, df):
    # Integrate out the joint innovation via its sum. This reference never uses a
    # Gamma precision, the proposal density, or the filter's Student-t code.
    cfg = ParticleFilterConfig(proposal="guided", measurement_student_df=df)
    vt, vf = 0.18**2, cfg.fluid_process_sd_kg**2
    total = vt + vf
    transition = norm(scale=math.sqrt(total))
    measurement = t(df, scale=cfg.measurement_sd_kg)

    def moment(power):
        def integrand(x):
            return x**power * transition.pdf(x) * measurement.pdf(residual - x)

        return quad(integrand, -np.inf, np.inf, epsabs=1e-14)[0]

    z = moment(0)
    mean = moment(1) / z
    variance = moment(2) / z - mean**2
    covariance = (variance - total) * vt * vf / total**2
    rng = np.random.default_rng(212)
    n = 100_000
    trend, fluid, log_w = _guided_update(
        rng.normal(0, math.sqrt(vt), n),
        rng.normal(0, math.sqrt(vf), n),
        np.zeros(n),
        residual,
        math.sqrt(vt),
        cfg,
        rng,
    )
    w = np.exp(log_w)
    assert w.mean() == pytest.approx(z, rel=0.02)
    w /= w.sum()
    assert w @ trend == pytest.approx(mean * vt / total, abs=0.004)
    assert w @ fluid == pytest.approx(mean * vf / total, abs=0.006)
    assert w @ (trend + fluid - mean) ** 2 == pytest.approx(variance, abs=0.004)
    assert w @ (trend * fluid) - (w @ trend) * (w @ fluid) == pytest.approx(covariance, abs=0.002)


@pytest.mark.parametrize("arm", ["bootstrap", "guided"])
def test_prior_is_sealed_before_observation(short_daily, arm):
    cfg = ParticleFilterConfig(proposal=arm, particles=600)
    rows = short_daily.copy()
    for i in (0, 12):
        rows[i] = rows[i].model_copy(update={"weight_kg": None})
    rows[-1] = rows[-1].model_copy(update={"energy_intake_kcal": None})
    base = run_particle_filter(rows, cfg)
    rows[-1] = rows[-1].model_copy(update={"weight_kg": 81.5})
    perturbed = run_particle_filter(rows, cfg)
    assert base[:-1] == perturbed[:-1]
    assert base[-1].prior_scale_weight_median_kg is not None
    assert base[-1].prior_scale_weight_median_kg == perturbed[-1].prior_scale_weight_median_kg
    assert base[-1].trend_weight_median_kg != perturbed[-1].trend_weight_median_kg
    assert "retrospective_initialization" in base[0].quality_flags
    for i, row in enumerate(base):
        assert ("guided_proposal" in row.quality_flags) == (arm == "guided" and i > 1 and i != 12)


def test_guidance_is_explicit_and_propagates_to_every_scenario(short_daily, monkeypatch):
    assert ParticleFilterConfig().proposal == "bootstrap"
    with pytest.raises(ValidationError):
        ParticleFilterConfig.model_validate({"proposal": "unknown"})
    run = cut.run_particle_filter_diagnostics
    proposals = []

    def record(rows, config, **kwargs):
        proposals.append(config.proposal)
        return run(rows, config, **kwargs)

    monkeypatch.setattr(cut, "run_particle_filter_diagnostics", record)
    cfg = cut.CutAnalysisConfig(filter=ParticleFilterConfig(proposal="guided", particles=600))
    result = cut.analyze_cut(short_daily, cfg)
    assert len(result.sensitivity) == 5
    assert proposals == ["guided"] * 5
