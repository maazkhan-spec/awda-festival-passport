# AWDA producer QR dependency

`qrcode-generator-1.4.4.js` is the unmodified `qrcode.js` from the
[qrcode-generator 1.4.4 npm archive](https://registry.npmjs.org/qrcode-generator/-/qrcode-generator-1.4.4.tgz).
Upstream: [Kazuhiko Arase’s qrcode-generator](https://github.com/kazuhikoarase/qrcode-generator).
The upstream MIT license and copyright notice are in `qrcode-generator.LICENSE.txt`.

- npm archive integrity: `sha512-HM7yY8O2ilqhmULxGMpcHSF1EhJJ9yBj8gvDEuZ6M+KGJ0YY2hKpnXvRD+hZPLrDVck3ExIGhmPtSdcjC+guuw==`
- Vendored JavaScript SHA-256: `18ae399f81182bc9de916e9c77b195df20cc58d6f2d55a62b085a299f1bf1780`

It is bundled so AWDA’s producer form can make posters offline after a successful
precache. To upgrade, verify the npm archive and license, then update the producer
script link and the service-worker version and precache list.
