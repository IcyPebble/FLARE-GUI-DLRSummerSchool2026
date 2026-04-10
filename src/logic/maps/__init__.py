import rasterio as rio
from rasterio.transform import from_bounds, AffineTransformer
from rasterio.warp import reproject, Resampling
from pyproj import Transformer, Geod
from ...utils import local_resource
import numpy as np
from collections import namedtuple
from skimage.draw import line
import matplotlib.cm as cm
import matplotlib.colors as colors

MapView = namedtuple("MapView", ["img", "transm", "transf", "crs"])

DEFAULT_CRS = "EPSG:4326"


# c: (lon, lat)
# size: r | (w, h)
# res: m / px
def mapview(c, size, res=None, crs=None):
    crs = crs or DEFAULT_CRS

    if isinstance(size, (int, float)):
        size = (2 * size,) * 2

    if res is None:
        res = max(size) / 255

    with rio.open(local_resource(lambda: "../../resources/maps/maps.vrt")) as vrt:
        transf = Transformer.from_crs(crs, vrt.crs, always_xy=True)

        x0, y0 = transf.transform(*c)
        xmin, xmax = x0 - size[0] / 2, x0 + size[0] / 2
        ymin, ymax = y0 - size[1] / 2, y0 + size[1] / 2

        w = int(size[0] / res)
        h = int(size[1] / res)

        dst_transform = from_bounds(xmin, ymin, xmax, ymax, w, h)
        dst = np.zeros((vrt.count, h, w), dtype=vrt.dtypes[0])

        img, transform = reproject(
            source=rio.band(vrt, list(range(1, vrt.count + 1))),
            destination=dst,
            src_transform=vrt.transform,
            src_crs=vrt.crs,
            dst_transform=dst_transform,
            dst_crs=vrt.crs,
            resampling=Resampling.nearest,
            dst_nodata=0,
        )

        img = img[:3].transpose(1, 2, 0)
        if img.shape[2] == 1:
            img = np.squeeze(img, axis=2)

        return MapView(img, transform, AffineTransformer(transform), vrt.crs)


def reproject_mapview(src: MapView, dst: MapView, dst_nodata=0):
    if len(src.img.shape) > 2:
        srcimg = src.img.transpose(2, 0, 1)
    else:
        srcimg = np.expand_dims(src.img, 0)

    if len(dst.img.shape) > 2:
        dstimg = dst.img.transpose(2, 0, 1)
    else:
        dstimg = np.expand_dims(dst.img, 0)

    assert srcimg.shape[0] == dstimg.shape[0]

    img, transform = reproject(
        source=srcimg.astype(dstimg.dtype),
        destination=np.zeros_like(dstimg),
        src_transform=src.transm,
        src_crs=src.crs,
        dst_transform=dst.transm,
        dst_crs=dst.crs,
        resampling=Resampling.nearest,
        dst_nodata=dst_nodata,
    )
    img = img[:3].transpose(1, 2, 0)
    if img.shape[2] == 1:
        img = np.squeeze(img, axis=2)

    return MapView(img, transform, AffineTransformer(transform), dst.crs)


def colorize_mapview(mapview: MapView, vmin=None, vmax=None, cmap="magma"):
    assert len(mapview.img.shape) == 2

    if vmin is None:
        vmin = np.nanmin(mapview.img)
    if vmax is None:
        vmax = np.nanmax(mapview.img)

    norm = colors.Normalize(vmin, vmax)
    cmap = cm.get_cmap(cmap)

    img = np.nan_to_num(mapview.img)
    img = (cmap(norm(img))[:, :, :3] * 255).astype(np.uint8)

    return mapview._replace(img=img)


def to_xy(row, col, mapview: MapView, crs=None):
    crs = crs or DEFAULT_CRS
    x, y = mapview.transf.xy(row, col)
    transf = Transformer.from_crs(mapview.crs, crs, always_xy=True)

    return transf.transform(x, y)


def to_rowcol(x, y, mapview: MapView, crs=None):
    crs = crs or DEFAULT_CRS
    transf = Transformer.from_crs(crs, mapview.crs, always_xy=True)
    _x, _y = transf.transform(x, y)

    return mapview.transf.rowcol(_x, _y)


def lonlat_to_meters(x1, y1, x2, y2, crs=None):
    crs = crs or DEFAULT_CRS
    g = Geod(crs)
    _, _, dist = g.inv(x1, y1, x2, y2)

    return dist


def size_to_bounds(c, w, h, crs=None):
    crs = crs or DEFAULT_CRS

    to_wgs84 = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
    x, y = to_wgs84.transform(*c)
    aeqd = f"+proj=aeqd +lat_0={y} +lon_0={x} +datum=WGS84 +units=m"
    from_aeqd = Transformer.from_crs(aeqd, crs, always_xy=True)

    west, south = from_aeqd.transform(-w / 2, -h / 2)
    east, north = from_aeqd.transform(w / 2, h / 2)
    return west, south, east, north


def mapview_from_bounds(img, west, south, east, north, crs=None):
    crs = crs or DEFAULT_CRS

    h, w, *_ = img.shape
    transm = from_bounds(west, south, east, north, w, h)
    transf = AffineTransformer(transm)

    return MapView(img, transm, transf, crs)


def save_mapview(path, mapview: MapView):
    with rio.open(
        str(path),
        "w",
        driver="GTiff",
        height=mapview.img.shape[0],
        width=mapview.img.shape[1],
        count=1,
        dtype=mapview.img.dtype,
        crs=mapview.crs,
        transform=mapview.transm,
        nodata=np.nan,
    ) as dst:
        dst.write(mapview.img, 1)


def mark(c, mapview: MapView, size=5, color=[255, 0, 0], crs=None):
    row, col = to_rowcol(*c, mapview, crs)

    topleft = (row - size, col - size)
    topright = (row - size, col + size)
    bottomleft = (row + size, col - size)
    bottomright = (row + size, col + size)

    mapview.img[line(*topleft, *bottomright)] = color
    mapview.img[line(*bottomleft, *topright)] = color

    return mapview
