from pybind11.setup_helpers import Pybind11Extension, build_ext
from setuptools import setup

setup(name="tb_search",
      ext_modules=[Pybind11Extension("tb_search", ["tb_search.cpp"], cxx_std=17)],
      cmdclass={"build_ext": build_ext})
