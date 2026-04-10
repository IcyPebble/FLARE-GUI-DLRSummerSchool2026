import matplotlib.pyplot as plt
import numpy as np
import matplotlib

matplotlib.use("agg")


def rH_to_ppm(rH, temperature, altitude) -> float | None:
    if None in (rH, temperature, altitude):
        return None

    t = temperature - 273.15
    p = 1013.25 * np.exp(-altitude / 8434.5)
    p_sat = 6.1121 * np.exp((18.678 - (t / 234.5)) * (t / (257.14 + t)))
    p_h2o = (rH / 100) * p_sat
    ppm = (p_h2o / p) * 10**6

    return ppm


"""
M_k = {
    "air": 0.02896 / 1.40,
    "H2O": 0.01802 / 1.33,
    "CO2": 0.04401 / 1.30,
    "H2S": 0.03408 / 1.33,
    "SO2": 0.06407 / 1.26,
}


def calculate_SO2(speed_of_sound, temperature, h2o, co2, h2s) -> float:
    R = 8.31446261815324
    mean_M_k = (R * temperature) / (speed_of_sound**2)

    m = (
        mean_M_k
        - (h2o / 10**6) * M_k["H2O"]
        - (co2 / 10**6) * M_k["CO2"]
        - (h2s / 10**6) * M_k["H2S"]
    )
    r = (10**6 - (h2o + co2 + h2s)) / 10**6

    a = M_k["air"]
    b = M_k["SO2"]
    p = (a * r - m) / (a - b)

    return max(p * 10**6, 0)
"""


def plot_concentrations(c):
    fig, ax = plt.subplots()
    fig.tight_layout(pad=0)

    labels = ["H2O", "CO2", "H2S"]  # , "SO2"]
    values = [c[l] or 0.0001 for l in labels]

    ax.set_ylabel("c in ppm")
    ax.set_yscale("log")
    ax.set_ylim(1, 10**6)
    ax.set_xticks(np.arange(len(labels)), labels)
    ax.bar(np.arange(len(labels)), values, label=labels)

    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    img = np.asarray(renderer.buffer_rgba(), dtype=np.uint8)

    plt.close(fig)

    return img
