import BlueprintMark from './BlueprintMark';
import './Intro.css';

/** Once per session: the inline script in <head> sets html.no-intro on later page loads and with reduced motion,
 *  so this overlay never shows twice. Rendered on the server, so it covers the page before hydration; CSS removes it. */
export const introInit = `try{var s=sessionStorage;if(s.getItem('bmg.intro')||matchMedia('(prefers-reduced-motion: reduce)').matches)document.documentElement.classList.add('no-intro');else s.setItem('bmg.intro','1')}catch(e){document.documentElement.classList.add('no-intro')}`;

export default function Intro() {
  return (
    <div className="intro" aria-hidden="true">
      <div className="intro-in">
        <BlueprintMark size={148} />
        <div className="intro-word"><b>BMG</b><small>Build Market Group</small></div>
      </div>
    </div>
  );
}
