################################################################################
#
# ble_daemon (reused from pi_gateway)
#
################################################################################

BLE_DAEMON_VERSION = 1.0
BLE_DAEMON_SITE = $(BR2_EXTERNAL_PI_CAM_PATH)/../pi_gateway/package/ble_daemon/src
BLE_DAEMON_SITE_METHOD = local

$(eval $(cmake-package))

define BLE_DAEMON_INSTALL_TARGET_CMDS
	$(INSTALL) -D -m 0755 $(@D)/ble_daemon $(TARGET_DIR)/usr/bin/ble_daemon
endef
