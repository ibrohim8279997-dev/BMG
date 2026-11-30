'use client';
import { useEffect, useRef } from 'react';
import type { RenderJob } from '@/lib/render/job';

declare global { interface Window { __bmgRender?: (job: RenderJob) => Promise<string> } }

/** Full-viewport canvas with the same engine the calculator uses, on the best tier: build, set the view,
 *  wait until every texture and model has landed, then return the frame as a PNG data URL. */
export default function RenderStage() {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    let destroy = () => {};
    void import('@/lib/house/cfg/engine').then(({ createConfigurator }) => {
      if (!canvas.current) return;
      let exploded = false;   // the page is reused between jobs: track the cutaway state to set it, not toggle it
      const e = createConfigurator(canvas.current, { onSelect: () => {}, onState: (st) => { exploded = st.exploded; } });
      destroy = e.destroy;
      e.setQuality('high'); e.setAuto(false);
      window.__bmgRender = async (job) => {
        e.setTime(job.design.time, job.design.season);
        e.build(job.design, job.roof, (k) => job.looks[k], job.prog);
        e.setLevel('');
        if ((job.view.mode === 'cutaway') !== exploded) e.toggleExplode();
        if (job.view.level) e.setLevel(job.view.level);
        e.view(job.view); e.settle();
        await e.idle(); e.settle(); await e.idle(4000);
        return e.shot(1);
      };
    });
    return () => { delete window.__bmgRender; destroy(); };
  }, []);
  return (
    <div style={{ position: 'fixed', inset: 0 }}>
      <canvas ref={canvas} style={{ width: '100%', height: '100%', display: 'block' }} />
    </div>
  );
}
