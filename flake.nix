{
  description = "canvas-lms-mcp: dev shell with Python + uv (dependencies managed by uv.lock)";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs = { self, nixpkgs, flake-utils }:
    flake-utils.lib.eachDefaultSystem (system:
      let
        pkgs = import nixpkgs { inherit system; };
        python = pkgs.python313;

        # Native libraries that prebuilt manylinux wheels (numpy, onnxruntime,
        # pymupdf, lxml, ...) expect to find at runtime.
        runtimeLibs = with pkgs; [
          stdenv.cc.cc.lib # libstdc++, libgcc_s
          zlib
        ];
      in
      {
        devShells.default = pkgs.mkShell {
          packages = [ python pkgs.uv ];

          env = {
            # Make uv use the Nix-provided interpreter instead of downloading one.
            UV_PYTHON = "${python}/bin/python3";
            UV_PYTHON_DOWNLOADS = "never";
            UV_PYTHON_PREFERENCE = "only-system";
            LD_LIBRARY_PATH = pkgs.lib.makeLibraryPath runtimeLibs;
          };

          shellHook = ''
            uv sync --all-packages --frozen
            source .venv/bin/activate
          '';
        };
      });
}
