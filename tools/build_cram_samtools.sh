#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
version=1.23.1
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
cd "$scratch"
curl -fLsS --retry 3 "https://github.com/samtools/samtools/releases/download/$version/samtools-$version.tar.bz2" -o samtools.tar.bz2
echo "32266198a4bc6a6df395d8526688c9697d9c8e472f888c749fdde2e08ea88dd2  samtools.tar.bz2" | sha256sum -c - 2>/dev/null \
  || echo "32266198a4bc6a6df395d8526688c9697d9c8e472f888c749fdde2e08ea88dd2  samtools.tar.bz2" | shasum -a 256 -c -
tar -xf samtools.tar.bz2
cd "samtools-$version"
options=(--without-curses --disable-libcurl --disable-bz2 --disable-lzma --without-libdeflate)
if [[ ${1:-desktop} == android ]]; then
    abi="$2"
    case "$abi" in
      arm64-v8a) triple=aarch64-linux-android; host=$triple ;;
      armeabi-v7a) triple=armv7a-linux-androideabi; host=arm-linux-androideabi ;;
      x86_64) triple=x86_64-linux-android; host=$triple ;;
      *) exit 2 ;;
    esac
    bin="$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/linux-x86_64/bin"
    export REAL_ANDROID_CC="$bin/${triple}24-clang"
    # htslib generates additional makefiles during make; bionic supplies pthread.
    cat > "$scratch/android-cc" <<'WRAPPER'
#!/usr/bin/env bash
args=()
for arg in "$@"; do
    if [[ "$arg" != -lpthread ]]; then args+=("$arg"); fi
done
exec "$REAL_ANDROID_CC" "${args[@]}"
WRAPPER
    chmod +x "$scratch/android-cc"
    export CC="$scratch/android-cc" AR="$bin/llvm-ar" RANLIB="$bin/llvm-ranlib"
    export LDFLAGS="-Wl,-z,max-page-size=16384"
    options+=(--host="$host")
    destination="$root/android/app/src/main/jniLibs/$abi/libymt_samtools.so"
else
    destination="$root/cram_assets/bin/samtools"
fi
./configure "${options[@]}"
make -j 4 samtools
mkdir -p "$(dirname "$destination")"
cp samtools "$destination"
chmod 755 "$destination"
if [[ ${1:-desktop} == desktop ]]; then
    cp LICENSE "$(dirname "$destination")/SAMTOOLS-LICENSE"
    cp htslib*/LICENSE "$(dirname "$destination")/HTSLIB-LICENSE"
else
    # אנדרואיד: נוסח הרישיונות נארז באפליקציה ומוצג מ"אודות"
    mkdir -p "$root/cram_assets/licenses"
    cp LICENSE "$root/cram_assets/licenses/SAMTOOLS-LICENSE.txt"
    cp htslib*/LICENSE "$root/cram_assets/licenses/HTSLIB-LICENSE.txt"
fi
