"""The Control Server of 5Dx Editor: videos by code, the master clock, headsets and motion controllers.

Its devices speak protocol 5dx/1: 5Dx Player and this Editor's show service (``5dx controller run``).
"""

from fivedx_studio import __version__

PRODUCT_NAME = "5Dx-Control-Server"

__all__ = ["PRODUCT_NAME", "__version__"]
