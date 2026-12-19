import { useEffect, useRef, useState } from "react";

export function BookLogo() {
  return (
      <svg aria-hidden="true" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><circle cx="8" cy="8" r="6.5"/><path d="M13 13L18 18M5 9L8 6L11 9M8 6V14"/></svg>
  );
}

export function Bookshelf() {
  return (
      <svg className="shelf" viewBox="0 0 180 140" aria-hidden="true" fill="none" strokeLinecap="round" strokeLinejoin="round">
      <ellipse cx="88" cy="126" rx="80" ry="5" fill="#87593e" opacity=".12"/>
      <g stroke="#737e56" strokeWidth="1.6"><path d="M68 95Q39 72 38 29M55 80Q46 65 18 64M45 61Q42 48 59 36"/>
      <g stroke="none" fill="#929768"><path d="M39 43Q24 33 34 12Q43 25 39 43M43 59Q24 54 20 36Q38 43 43 59M42 55Q46 31 64 29Q61 43 42 55M30 65Q16 68 9 57Q25 57 30 65M52 73Q47 56 63 51Q62 62 52 73"/></g></g>
      <g stroke="#744832" strokeWidth="1.6"><path d="M45 107L150 106Q146 115 151 124L45 125Q33 116 45 107Z" fill="#f3dfb8"/><path d="M150 106L44 106C32 106 32 125 44 125H151" stroke="#b65636" strokeWidth="5"/><path d="M48 111L142 110M45 118H144" stroke="#c39c6c" strokeWidth="1"/>
      <g transform="rotate(4 96 94)"><path d="M54 89H146Q153 97 146 104H54Q57 95 54 89" fill="#e8d0aa"/><path d="M54 89H145C154 89 154 104 145 104H54" stroke="#526e61" strokeWidth="4"/><path d="M69 93H139M62 99H133" stroke="#c39c6c" strokeWidth="1"/><path d="M82 94V116L88 111L93 116V94" fill="#dca142" stroke="none"/></g>
      <g transform="rotate(-6 100 82)"><rect x="65" y="67" width="74" height="18" rx="4" fill="#ce7449"/><path d="M72 69V83M77 69V83M129 69V83M93 76H114" stroke="#fae7b9"/></g></g>
      <path fill="#c18b41" d="M101 23L104 34L114 37L104 40L101 51L98 40L88 37L98 34Z M137 45L139 50L144 52L139 54L137 59L135 54L130 52L135 50Z"/></svg>
  );
}

export function Fox({ busy, finished }: { busy: boolean; finished: boolean }) {
  const [greeting, setGreeting] = useState(0);
  const reading = useRef(busy);

  useEffect(() => {
    if (reading.current && finished) setGreeting((n) => n + 1);
    reading.current = busy;
  }, [busy, finished]);

  return (
    <button
      type="button"
      aria-label="和小狐狸打招呼"
      className={`fox${busy ? " busy" : ""}${greeting ? " happy" : ""}`}
      onClick={() => setGreeting((n) => n + 1)}
      onAnimationEnd={(event) => {
        if (event.animationName === "foxlove") setGreeting(0);
      }}
    >
      <svg key={greeting} className="foxpic" viewBox="0 0 220 164" aria-hidden="true" fill="none" strokeLinecap="round" strokeLinejoin="round">
      <ellipse cx="115" cy="148" rx="96" ry="7" fill="#714832" opacity=".13"/>
      <g className="tail"><path d="M107 127C132 96 151 117 164 86Q174 64 188 63C209 92 198 142 160 146Q120 153 107 127" fill="#d36031" stroke="#814326" strokeWidth="2"/>
      <path d="M159 96L175 98L172 107L186 103L185 113L197 106Q200 80 188 64Q174 66 165 87Z" fill="#fff0cf"/>
      <path d="M145 137Q168 138 181 120M158 141Q176 138 182 130" stroke="#a84324" strokeWidth="1.6"/></g>
      <path d="M51 138Q44 92 86 85Q146 83 145 140Z" fill="#ce5828" stroke="#703920" strokeWidth="2"/>
      <path d="M66 102Q94 94 122 103L114 131L76 132Z" fill="#ffeac7"/>
      <path d="M60 93Q89 112 130 94L135 108Q90 122 55 106Z" fill="#637b66" stroke="#394935" strokeWidth="2"/>
      <path d="M118 108L135 104L150 130L131 135Z" fill="#718b71" stroke="#394935" strokeWidth="2"/>
      <path d="M129 125L144 120M131 130L147 125" stroke="#ffe3a5" strokeWidth="2"/>
      <g className="foxhead">
      <path d="M43 64Q34 37 39 15Q42 8 72 35Q89 29 109 35Q125 16 142 12Q148 33 140 61L151 75L142 76L147 83Q124 106 91 105Q55 106 34 84L39 81L30 76Z" fill="#e3783b" stroke="#753e29" strokeWidth="2.3"/>
      <path d="M48 53L45 25L64 41ZM117 41L137 23L134 52Z" fill="#753c2b"/>
      <path d="M48 51L50 36L58 44M124 43L134 34L131 51" fill="#e2a178"/>
      <path d="M36 75Q58 58 90 82Q117 59 144 76L138 79L144 83Q116 105 91 103Q61 104 37 84L43 81Z" fill="#fff1d4"/>
      <path d="M78 43L83 39M87 42L90 38M96 42L99 39" stroke="#a94e28" strokeWidth="2"/>
      <g className="eyes" fill="#382c25"><ellipse cx="64" cy="72" rx="3.6" ry="5"/><ellipse cx="114" cy="72" rx="3.6" ry="5"/></g>
      <g stroke="#422e25" strokeWidth="2.2"><circle cx="64" cy="71" r="15"/><circle cx="115" cy="71" r="15"/><path d="M79 70Q90 65 100 70M48 68L41 64M130 68L139 62M83 89Q87 93 90 87Q93 93 97 89"/></g>
      <path d="M84 82Q90 79 96 82Q91 91 84 82" fill="#372921"/>
      <path d="M48 83L54 85M126 85L132 83" stroke="#eeaa81" strokeWidth="4"/>
      </g>
      <g stroke="#69442e" strokeWidth="2"><path d="M21 116L88 129L153 116L146 144L89 153L30 144Z" fill="#476757"/>
      <path d="M24 111Q62 108 88 126Q110 107 152 110L142 138Q108 136 88 148Q64 137 34 139Z" fill="#f7e3ba"/>
      <path d="M27 105Q63 102 88 124Q111 102 149 105L140 133Q110 131 88 146Q65 133 37 134Z" fill="#fff6de"/>
      <path d="M88 124V145M44 113Q67 114 78 123M47 121Q60 120 74 128M101 122Q119 113 135 113M102 128Q117 121 128 121" stroke="#bd9a72" strokeWidth="1.5"/>
      <path className="leaf" d="M88 124Q111 102 149 105L140 133Q110 131 88 146Z" fill="#fff3d7"/>
      <path d="M37 116Q25 111 26 124Q29 132 41 127Q49 121 37 116M143 116Q155 110 155 123Q152 132 139 127Q132 121 143 116" fill="#e58b55"/></g>
      <g className="spark" fill="#ce8c35"><path d="M169 24L172 34L182 37L172 40L169 51L166 40L156 37L166 34ZM191 37L193 43L199 45L193 47L191 53L189 47L183 45L189 43Z"/></g>
      <path className="love" d="M92 25C65 9 85 -3 92 8C103 -4 118 10 92 25" fill="#c94c32"/>
      </svg>
    </button>
  );
}
