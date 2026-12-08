# SPDX-License-Identifier: GPL-2.0-or-later

PKG_NAME="masqelec-cloud-system"
PKG_VERSION="2.3.25"
PKG_LICENSE="GPL"
PKG_SITE="https://github.com/masQelec/service.cloud.masqelec"
PKG_DEPENDS_TARGET="toolchain Python3 kodi xmlstarlet:host"
PKG_TOOLCHAIN="manual"
PKG_LONGDESC="Cloud masQelec and its Kodi repository"

makeinstall_target() {
  local archive="${PKG_DIR}/sources/service.cloud.masqelec-${PKG_VERSION}.zip"
  local addons="${INSTALL}/usr/share/kodi/addons"

  echo "c84eeb42c98399e76de08dfa1cbbad6d8191f997566c6f25ae332c46670baad5  ${archive}" | sha256sum -c -
  mkdir -p "${addons}"
  unzip -q "${archive}" -d "${addons}"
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
  install -Dm0644 "${PKG_DIR}/boot/masqelec-tvh-recovery.service" "${units}/masqelec-tvh-recovery.service"

  mkdir -p "${units}"/{kodi,service.tvheadend43,masqelec-tvh-recovery,masqelec-v2-recovery}.service.d
  printf '%s\n' '[Unit]' 'Wants=masqelec-tvh-recovery.service' 'After=masqelec-tvh-recovery.service' > "${units}/kodi.service.d/55-masqelec-cloud.conf"
  printf '%s\n' '[Unit]' 'Requires=masqelec-tvh-recovery.service' 'After=masqelec-tvh-recovery.service' '[Service]' 'TimeoutStopSec=60s' > "${units}/service.tvheadend43.service.d/55-masqelec-cloud.conf"

  # Redirect both the factory unit and any recognized legacy unit to the active addon copy.
  printf '%s\n' '[Service]' 'ExecStart=' 'ExecStart=/usr/bin/python3 /usr/lib/coreelec/cloud-early-boot.py tvheadend' > "${units}/masqelec-tvh-recovery.service.d/55-masqelec-cloud.conf"
  printf '%s\n' '[Service]' 'ExecStart=' 'ExecStart=/usr/bin/python3 /usr/lib/coreelec/cloud-early-boot.py rclone' > "${units}/masqelec-v2-recovery.service.d/55-masqelec-cloud.conf"
}
