from threading import Lock
from ..maps import DEFAULT_CRS, MapView, save_mapview
from pathlib import Path
import shutil
import geopandas as gpd
from shapely.geometry import Point
from osgeo import gdal
import rasterio as rio
from rasterio.merge import merge
from rasterio.transform import AffineTransformer
import numpy as np

gdal.UseExceptions()


class File:
    def __init__(self, path: Path):
        self.path = path
        self.export_types = {}
        self.lock = Lock()

    def append(self, *args, **kwargs):
        pass

    def save_as(self, path: Path, type=None):
        pass


class RasterFile(File):
    def __init__(self, path: Path):
        super().__init__(path)
        self.dir = self.path.parent
        self._merge_cache = [0, None]
        self.export_types = {
            "VRT": ".vrt",
            "GTiff": ".tif",
            "MergedGTiff": ".tif",
            "GPKG": ".gpkg",
            "COG": ".tif",
        }

    def _tif_count(self):
        return len(list(self.dir.glob("*.tif")))

    def _save_tif(self, mapview: MapView):
        file = self.dir / f"{self._tif_count()}.tif"
        save_mapview(file, mapview)

    def append(self, mapview: MapView):
        with self.lock:
            self._save_tif(mapview)
            gdal.BuildVRT(
                self.path,
                [f.absolute() for f in self.dir.glob("*.tif") if f.is_file()],
                srcNodata=np.nan,
                VRTNodata=np.nan,
            )

    def merged(self):
        files = list(self.dir.glob("*.tif"))
        n = len(files)

        if self._merge_cache[0] != n:
            srcs = [rio.open(f) for f in files]
            try:
                merged_sum, transm = merge(srcs, nodata=np.nan, method="sum", indexes=1)
                merged_sum = merged_sum.squeeze()
                merged_count, _ = merge(srcs, nodata=np.nan, method="count", indexes=1)
                merged_count = merged_count.squeeze()

                nodata = np.isnan(merged_sum) | np.isnan(merged_count)
                with np.errstate(divide="ignore", invalid="ignore"):
                    merged = merged_sum / merged_count
                merged[np.isnan(merged) & ~nodata] = 0

            finally:
                for src in srcs:
                    src.close()

            self._merge_cache = [
                n,
                MapView(merged, transm, AffineTransformer(transm), srcs[0].crs),
            ]

        return self._merge_cache[1]

    def save_as(self, path: Path, type="VRT"):
        if self._tif_count() == 0:
            raise FileNotFoundError("No data")

        if type == "VRT":
            for f in self.dir.iterdir():
                if f.suffix == ".vrt":
                    shutil.copy(f, path)
                else:
                    shutil.copy(f, path.parent)

        elif type == "MergedGTiff":
            merged = self.merged()
            if merged is None:
                raise FileNotFoundError("No data")

            save_mapview(path, merged)

        elif type == "GPKG":
            gdal.Translate(path, self.path, format=type, noData=-1)

        else:
            gdal.Translate(path, self.path, format=type)


class DataFile(File):
    def __init__(self, path: Path, attributes: list[str]):
        super().__init__(path)
        self.attributes = attributes

        self.export_types = {
            "GeoJSON": ".geojson",
            "ESRI Shapefile": ".shp",
            "CSV": ".csv",
            "GPKG": ".gpkg",
        }

    def _to_gdf(self, X, Y, *data, crs=None):
        return gpd.GeoDataFrame(
            data=dict(zip(self.attributes, data)),
            geometry=[Point(x, y) for x, y in zip(X, Y)],
            crs=crs or DEFAULT_CRS,
        )

    @property
    def _gdf(self):
        with self.lock:
            gdf = gpd.read_file(self.path)
        return gdf

    def append(self, X, Y, *data, crs=None):
        gdf = self._to_gdf(X, Y, *data, crs=crs)
        with self.lock:
            gdf.to_file(self.path, "GeoJSON", mode="a")

    def save_as(self, path, type="GeoJSON"):
        if not self.path.exists():
            raise FileNotFoundError("No data")

        self._gdf.to_file(path, type)
