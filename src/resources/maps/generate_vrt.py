from osgeo import gdal
from pathlib import Path
from inspect import getsourcefile

p = Path(getsourcefile(lambda: _)).parent

tiffiles = [f.absolute() for f in p.glob("*.tif") if f.is_file()]
out = p / "maps.vrt"

gdal.UseExceptions()
gdal.BuildVRT(out, tiffiles)
