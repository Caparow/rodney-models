{
  description = "Shared Blender modeling and mesh verification tools for Rodney models";
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-unstable";

  outputs = { nixpkgs, ... }:
    let
      systems = [ "aarch64-darwin" "x86_64-linux" "aarch64-linux" ];
    in {
      devShells = nixpkgs.lib.genAttrs systems (system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
          blender = if pkgs.stdenv.hostPlatform.isDarwin then
            pkgs.writeShellScriptBin "blender" ''
              exec /Applications/Blender.app/Contents/MacOS/Blender "$@"
            ''
          else pkgs.blender;
        in {
          default = pkgs.mkShellNoCC {
            packages = [ blender (pkgs.python3.withPackages (p: [ p.numpy p.manifold3d ])) ];
          };
        });
    };
}
