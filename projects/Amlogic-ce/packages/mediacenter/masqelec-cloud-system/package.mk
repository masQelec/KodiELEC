# SPDX-License-Identifier: GPL-2.0-or-later

PKG_NAME="masqelec-cloud-system"
PKG_VERSION="2.3.27.1"
PKG_LICENSE="GPL"
PKG_SITE="https://github.com/masQelec/service.cloud.masqelec"
PKG_DEPENDS_TARGET="toolchain Python3 kodi xmlstarlet:host tvheadend43 pvr.hts"
PKG_TOOLCHAIN="manual"
PKG_LONGDESC="Cloud masQelec and its Kodi repository"

makeinstall_target() {
  local archive="${PKG_DIR}/sources/service.cloud.masqelec-${PKG_VERSION}.zip"
  local cloud_archive="$archive"
  local addons="${INSTALL}/usr/share/kodi/addons"

  echo "0dd7ba28807501475478e13a08b42873fe34f05de26d5bc155d1245f6df6ba4f  ${archive}" | sha256sum -c -
  mkdir -p "${addons}"

  # Use the same add-on archives for the standalone and factory builds.
  (cd "$ROOT" && "$SCRIPTS/install_addon" tvheadend43)
  (cd "$ROOT" && "$SCRIPTS/install_addon" pvr.hts)
  for archive in "${TARGET_ADDONS}/service.tvheadend43/service.tvheadend43-21.3.22.zip" \
                 "${TARGET_ADDONS}/pvr.hts/pvr.hts-21.3.1.zip"; do
    unzip -q "${archive}" -d "${addons}"
  done

  unzip -q "${cloud_archive}" -d "${addons}"
  cp -a "${PKG_DIR}/sources/repository.masQelec" "${addons}/"
  chmod -R a+rX "${addons}/service.cloud.masqelec" "${addons}/repository.masQelec"
}

post_install() {
  local manifest="${INSTALL}/usr/share/kodi/system/addon-manifest.xml"
  xmlstarlet ed -L \
    -s '/addons[not(addon="service.cloud.masqelec")]' -t elem -n addon -v service.cloud.masqelec \
    -s '/addons[not(addon="repository.masQelec")]' -t elem -n addon -v repository.masQelec \
    -i '/addons/addon[text()="repository.masQelec" and not(@optional)]' -t attr -n optional -v true \
    "${manifest}"
}

post_makeinstall_target() {
  local units="${INSTALL}/usr/lib/systemd/system"
  install -Dm0755 "${PKG_DIR}/boot/cloud-early-boot.py" "${INSTALL}/usr/lib/coreelec/cloud-early-boot.py"
  install -Dm0755 "${PKG_DIR}/boot/tvheadend-select.py" "${INSTALL}/usr/lib/coreelec/tvheadend-select.py"
  install -Dm0644 "${INSTALL}/usr/share/kodi/addons/service.tvheadend43/system.d/service.tvheadend43.service" "${units}/service.tvheadend43.service"
  install -Dm0644 "${PKG_DIR}/boot/masqelec-tvh-recovery.service" "${units}/masqelec-tvh-recovery.service"

  mkdir -p "${units}"/{kodi,service.tvheadend43,masqelec-tvh-recovery,masqelec-v2-recovery}.service.d
  printf '%s\n' '[Unit]' 'Wants=masqelec-tvh-recovery.service' 'After=masqelec-tvh-recovery.service' > "${units}/kodi.service.d/55-masqelec-cloud.conf"
  printf '%s\n' '[Unit]' 'Requires=masqelec-tvh-recovery.service' 'After=masqelec-tvh-recovery.service' '[Service]' 'TimeoutStopSec=60s' > "${units}/service.tvheadend43.service.d/55-masqelec-cloud.conf"

  # Override ExecStart in both the vendor unit and Kodi's persistent unit.
  printf '%s\n' '[Service]' 'ExecStart=' 'ExecStart=/usr/bin/python3 /usr/lib/coreelec/tvheadend-select.py' > "${units}/service.tvheadend43.service.d/70-masqelec-tvh-launch.conf"
  # Select the Cloud copy for the recovery helpers.
  printf '%s\n' '[Service]' 'ExecStart=' 'ExecStart=/usr/bin/python3 /usr/lib/coreelec/cloud-early-boot.py tvheadend' > "${units}/masqelec-tvh-recovery.service.d/55-masqelec-cloud.conf"
  printf '%s\n' '[Service]' 'ExecStart=' 'ExecStart=/usr/bin/python3 /usr/lib/coreelec/cloud-early-boot.py rclone' > "${units}/masqelec-v2-recovery.service.d/55-masqelec-cloud.conf"
}
