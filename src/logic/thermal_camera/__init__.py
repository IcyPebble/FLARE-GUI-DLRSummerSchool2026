import matplotlib.pyplot as plt
import numpy as np
import matplotlib
from ..maps import MapView, size_to_bounds, mapview_from_bounds, to_xy
from skimage.transform import rotate

matplotlib.use("agg")


def plot_temperature(temperature, vrange=(None, None), cmap="magma"):
    fig, ax = plt.subplots()
    fig.tight_layout(pad=0)
    ax.axis("off")

    im = ax.imshow(temperature, cmap=cmap, vmin=vrange[0], vmax=vrange[1])
    fig.colorbar(im)

    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    img = np.asarray(renderer.buffer_rgba(), dtype=np.uint8)

    plt.close(fig)

    return img


FOV = np.array([56, 42])


def to_mapview(temperature, center, altitude, orientation):
    alpha = np.deg2rad(FOV / 2)
    w, h = 2 * np.tan(alpha) * altitude

    beta = np.deg2rad(orientation)
    w_rot = np.abs(w * np.cos(beta)) + np.abs(h * np.sin(beta))
    h_rot = np.abs(w * np.sin(beta)) + np.abs(h * np.cos(beta))

    img_rot = rotate(temperature, 360 - orientation, resize=True, cval=np.nan)

    bounds = size_to_bounds(center, w_rot, h_rot)
    view = mapview_from_bounds(img_rot, *bounds)
    return view


def to_data(mapview: MapView, div):
    img = mapview.img
    data = []

    block = min(*img.shape) // (div + 1)
    r, rr = (0, 0)
    while rr < img.shape[0]:
        rr = min(img.shape[0], rr + block)

        c, cc = (0, 0)
        while cc < img.shape[1]:
            cc = min(img.shape[1], cc + block)

            frame = img[r:rr, c:cc]
            if np.isnan(frame).sum() / frame.size < 0.8:
                v = np.nanmean(frame)
                x, y = to_xy((r + rr - 1) / 2, (c + cc - 1) / 2, mapview)
                data.append([x, y, v])

            c = cc

        r = rr

    return np.array(data)
