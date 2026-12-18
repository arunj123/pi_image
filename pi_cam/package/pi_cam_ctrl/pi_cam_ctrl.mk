################################################################################
#
# pi_cam_ctrl
#
################################################################################

PI_CAM_CTRL_VERSION = 1.0.0
PI_CAM_CTRL_SITE = $(BR2_EXTERNAL_PI_CAM_PATH)/package/pi_cam_ctrl/src
PI_CAM_CTRL_SITE_METHOD = local
PI_CAM_CTRL_LICENSE = MIT

define PI_CAM_CTRL_INSTALL_TARGET_CMDS
	$(INSTALL) -D -m 0755 $(@D)/target/$(RUSTC_TARGET_NAME)/release/pi_cam_ctrl \
		$(TARGET_DIR)/usr/bin/pi-cam-ctrl
endef

$(eval $(cargo-package))
