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

  echo "59f2d3e458b667e652a5e6bcb0db0c722bfa8552d80fb084d4747ac597c3af1d  ${archive}" | sha256sum -c -
  mkdir -p "${addons}"
  unzip -q "${archive}" -d "${addons}"
  cp -a "${PKG_DIR}/sources/repository.masQelec" "${addons}/"
}

post_install() {
  local manifest="${INSTALL}/usr/share/kodi/system/addon-manifest.xml"
  xmlstarlet ed -L \
    -s '/addons[not(addon="service.cloud.masqelec")]' -t elem -n addon -v service.cloud.masqelec \
    -s '/addons[not(addon="repository.masQelec")]' -t elem -n addon -v repository.masQelec \
    "${manifest}"
}
