# Hashes of the package's fixed-output inputs (see nix/package.nix). `scripts/update-nix-hashes.sh`
# recomputes them; a lock file change makes the build fail until it was run.
{
  npm = {
    admin  = "sha256-hbXfknXsqMxmx3A2vvMVmifG1piOYcQDxeXzW1MzWj8=";
    screen = "sha256-RwVgTkkzP/vZVVrgFbeSZye9DF4he43+eW313cTIdds=";
  };
  pythonWheels = {
    x86_64-linux  = "sha256-6PBgMxkOmn9bzQXe+KorRlyV7lW32W97tWZl9KZZR2c=";
    aarch64-linux = "sha256-ICqlhj0bD7ZGVHim5zFM28bf1EcvRlOmVKALYvhv/a4=";
  };
}
