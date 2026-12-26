# Hashes of the package's fixed-output inputs (see nix/package.nix). `scripts/update-nix-hashes.sh`
# recomputes them; a lock file change makes the build fail until it was run.
{
  npm = {
    admin  = "sha256-vlamJtXzZgSJDf0yDzrIAx6nJFTkR9cnxdcWdX6TK94=";
    screen = "sha256-6I+xDz5NBVTekMTNsZyKYMlSiuscI/YzdVj+cgUHUiI=";
  };
  pythonWheels = {
    x86_64-linux  = "sha256-6PBgMxkOmn9bzQXe+KorRlyV7lW32W97tWZl9KZZR2c=";
    aarch64-linux = "sha256-ICqlhj0bD7ZGVHim5zFM28bf1EcvRlOmVKALYvhv/a4=";
  };
}
