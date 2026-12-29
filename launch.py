"""Keep the same startup path as the previous Pip installer."""
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).resolve().with_name('NipunJr.pyz')),run_name='__main__')
