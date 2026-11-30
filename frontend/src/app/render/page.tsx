import RenderStage from './RenderStage';

/** Stage the server renderer (src/lib/render/server.ts) drives through window.__bmgRender. Shows nothing on its own. */
export default function RenderPage() {
  return <RenderStage />;
}
