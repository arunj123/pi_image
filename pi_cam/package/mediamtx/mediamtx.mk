################################################################################
#
# mediamtx
#
################################################################################

MEDIAMTX_VERSION = 1.22.1
MEDIAMTX_SOURCE = mediamtx_v$(MEDIAMTX_VERSION)_linux_arm64.tar.gz
MEDIAMTX_SITE = https://github.com/bluenviron/mediamtx/releases/download/v$(MEDIAMTX_VERSION)
MEDIAMTX_LICENSE = MIT
MEDIAMTX_STRIP_COMPONENTS = 0

define MEDIAMTX_INSTALL_TARGET_CMDS
	$(INSTALL) -D -m 0755 $(@D)/mediamtx $(TARGET_DIR)/usr/bin/mediamtx
endef

$(eval $(generic-package))
