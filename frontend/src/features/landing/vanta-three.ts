// The three.js classes Vanta NET (0.5.24) actually touches. Passing this instead of the whole
// namespace lets the bundler drop the rest of three from the lazy chunk.
// three stays pinned to r134, the release Vanta is written against (it still uses `VertexColors`).
export {
  AdditiveBlending,
  AmbientLight,
  BufferAttribute,
  BufferGeometry,
  Color,
  DynamicDrawUsage,
  Group,
  LineBasicMaterial,
  LineSegments,
  Mesh,
  MeshLambertMaterial,
  Object3D,
  PerspectiveCamera,
  Scene,
  SphereGeometry,
  SpotLight,
  Vector2,
  Vector3,
  VertexColors,
  WebGLRenderer,
} from "three";
