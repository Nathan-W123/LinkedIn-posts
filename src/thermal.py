"""Numbers behind "the fire is hotter than what melts the aluminium" (see sources.md)."""
from . import engine as e

AL_MELT_C = 660.3                         # pure aluminium
AL_ALLOY_SOLIDUS_C = 555.0                # typical Al-Si casting alloy starts to melt; UNCONFIRMED
GAS_PEAK_C_SOURCE = 2200.0                # about 2500 K, textbook peak burned-gas value
SAFE_WORDING = ("The fire peaks above 2,000 °C. Aluminium melts at 660 °C.",
                "The fire is more than a thousand degrees hotter than what melts aluminium.")


def numbers():
    peak_K = float(e.cycle()["T"].max())
    al_K = AL_MELT_C + 273.15
    return dict(model_peak_K=peak_K, model_peak_C=peak_K - 273.15,
                model_cycle_mean_C=float(e.cycle()["T"].mean()) - 273.15,
                margin_C=peak_K - al_K,
                ratio_kelvin=peak_K / al_K,           # the physically meaningful ratio
                ratio_celsius=(peak_K - 273.15) / AL_MELT_C,   # depends on the scale: avoid
                ratio_celsius_source=GAS_PEAK_C_SOURCE / AL_MELT_C)
