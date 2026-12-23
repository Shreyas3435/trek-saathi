/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_URL: string;
  // Map tile URL template. Defaults to OpenStreetMap's standard tiles. Set to
  // "off" to disable the interactive map and show only the text/links version.
  readonly VITE_MAP_TILE_URL?: string;
  // Attribution HTML shown on the map. Required if you change the tile provider.
  readonly VITE_MAP_ATTRIBUTION?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
