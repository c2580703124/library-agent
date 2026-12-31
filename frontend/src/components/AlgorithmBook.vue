<template>
  <svg class="folio" viewBox="0 0 620 560" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="一本翻开的书，放大镜在书页上寻找匹配的星星">
    <defs>
      <pattern id="paperGrid" width="13" height="13" patternUnits="userSpaceOnUse">
        <circle cx="2" cy="2" r="1.15" fill="#cec7e0"/>
      </pattern>
      <pattern id="inkDots" width="5" height="5" patternUnits="userSpaceOnUse">
        <circle cx="2" cy="2" r=".85" fill="#1c1335"/>
      </pattern>
      <linearGradient id="paperLeft"><stop stop-color="white"/><stop offset=".74" stop-color="#f9f6ff"/><stop offset="1" stop-color="#c7b7ff"/></linearGradient>
      <linearGradient id="paperRight"><stop stop-color="#dbd0ff"/><stop offset=".3" stop-color="#fff"/><stop offset="1" stop-color="#f6f3ff"/></linearGradient>
      <linearGradient id="glass" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#fff" stop-opacity=".95"/><stop offset="1" stop-color="#c7baff" stop-opacity=".85"/></linearGradient>
      <path id="glint" d="M0 -24 Q2 -3 20 0 Q2 2 0 24 Q-2 2 -20 0 Q-2 -3 0 -24Z"/>
    </defs>
    <rect x="60" y="51" width="500" height="440" rx="180" fill="url(#paperGrid)" opacity=".64"/>
    <g stroke="#9e86fb" stroke-width="1.6">
      <ellipse cx="308" cy="288" rx="300" ry="126" transform="rotate(-28 308 288)" stroke-dasharray="6 7" class="orbit"/>
      <ellipse cx="304" cy="288" rx="276" ry="165" transform="rotate(28 304 288)" opacity=".55"/>
    </g>
    <path d="M113 416L324 515L550 370L320 305Z" fill="url(#inkDots)" opacity=".28"/>
    <g stroke="#191625" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round" class="binding">
      <path d="M61 232L271 272L430 144L548 331L367 468Q345 489 320 477L128 403Z" fill="#181528"/>
      <path d="M61 222L271 263L430 134L548 321L367 458Q345 479 320 467L128 393Z" fill="#a58aff"/>
      <path d="M129 384L319 454Q344 467 361 448L529 314L510 284L331 383L144 339Z" fill="#d3c7ff"/>
      <path d="M80 213L146 374Q248 386 326 447L350 445L526 308L512 268L420 132L266 244Z" fill="#fbfaff"/>
      <path d="M350 445L351 412L517 274L526 308Z" fill="#d5c8ff"/>
      <g stroke-width="1.2" stroke="#65598b">
        <path v-for="n in 5" :key="n" :d="'M'+(140+n)+' '+(350+4*n)+' Q254 '+(368+4*n)+' 330 '+(425+4*n)"/>
        <path v-for="n in 5" :key="'line'+n" :d="'M351 '+(412+5*n)+' L'+(515+1.8*n)+' '+(271+5.7*n)"/>
      </g>
      <path d="M77 207Q182 164 264 252L350 421Q239 335 142 354Z" fill="#e3dbff"/>
      <path d="M264 252Q300 148 417 124L519 286Q431 301 350 421Z" fill="#bba7ff"/>
      <path d="M72 191Q173 153 264 252L350 421Q248 305 145 338Z" fill="url(#paperLeft)"/>
      <path d="M264 252Q299 133 413 106L512 268Q404 295 350 421Z" fill="url(#paperRight)"/>
      <path d="M264 252Q301 319 350 421" stroke="#6f54c3"/>
      <path d="M349 419Q283 269 211 223Q233 307 251 329Q312 362 349 419Z" fill="#eeebff" stroke="none" opacity=".6"/>
      <path d="M217 350L248 361L273 422L253 408L241 419Z" fill="#d4ff39"/>
      <path d="M217 350L248 361L251 369L220 357Z" fill="#161322" stroke="none"/>
      <g fill="none" stroke="#73668e" stroke-width="2">
        <path d="M118 214Q164 202 194 222" stroke="#181729" stroke-width="4"/>
        <path v-for="i in 5" :key="i" :d="'M'+ (122+7*i)+' '+(231+14*i)+' q61 -12 124 45'"/>
        <path d="M167 313Q209 310 238 326"/>
        <path d="M329 314Q370 238 465 214M338 330Q385 249 472 230M346 345Q393 268 426 263"/>
      </g>
      <path d="M351 421Q321 294 273 239Q277 151 348 104L411 241Q370 292 351 421Z" fill="#ad91ff" opacity=".15" stroke="none"/>
      <path d="M270 250Q259 154 316 101L370 211Q341 292 350 421Q316 331 270 250Z" fill="url(#paperRight)"/>
      <path d="M283 243Q274 176 309 135M291 255Q283 191 317 148M300 268Q290 206 324 161" stroke="#9a8cb8" stroke-width="1.5"/>
    </g>
    <g class="lens" stroke="#1e1830" stroke-linejoin="round" stroke-width="3">
      <path d="M464 228L486 209L561 284Q576 301 555 315Q544 321 533 311Z" fill="#181425"/>
      <path d="M482 254L507 230L561 284Q570 295 556 307Q544 317 533 306Z" fill="#ceff36"/>
      <path d="M500 247L546 293" stroke="#fff" stroke-width="4" stroke-linecap="round"/>
      <circle cx="421" cy="177" r="85" fill="#191523"/>
      <circle cx="426" cy="168" r="85" fill="#9267ff"/>
      <circle cx="426" cy="168" r="70" fill="url(#glass)"/>
      <path d="M377 135Q389 113 413 110" stroke="white" stroke-width="7" stroke-linecap="round"/>
      <use href="#glint" transform="translate(426 166) scale(1.76)" fill="#d3ff31" stroke-width="1.6"/>
      <use href="#glint" transform="translate(460 193) scale(.48)" fill="#1b142c"/>
    </g>
    <g stroke="#1d1827" stroke-width="2.4">
      <use href="#glint" transform="translate(143 117) scale(1.25)" fill="#ccff31" class="spark"/>
      <use href="#glint" transform="translate(559 363) scale(.78)" fill="#9369ff"/>
      <use href="#glint" transform="translate(197 85) scale(.52)" fill="#191523"/>
      <circle cx="88" cy="411" r="9" fill="#cfff38"/>
      <circle cx="535" cy="125" r="7" fill="#976cff"/>
      <path d="M62 257v20m-10-10h20m395 166v20m-10-10h20M289 48v15m-7.5-7.5h15"/>
    </g>
    <g class="badge" stroke="#171420" stroke-width="2.5" stroke-linejoin="round">
      <path d="M74 283L132 305V356L115 350L93 362L94 342L74 334Z" fill="#191425"/>
      <path d="M79 278L137 300V351L120 345L98 357L99 337L79 329Z" fill="#976cff"/>
      <path d="M109 330C101 320 90 309 95 302Q101 295 109 307Q116 301 122 309C129 320 118 325 109 330Z" fill="white" stroke-width="1.8"/>
    </g>
  </svg>
</template>

<style scoped>
.folio{width:100%;overflow:visible}
.binding{animation:floatBook 5s ease-in-out infinite}
.lens{animation:inspect 6s ease-in-out infinite}
.badge{animation:floatBook 3.4s ease-in-out infinite reverse}
.orbit{animation:dash 32s linear infinite}
.spark{animation:twinkle 2.5s ease-in-out infinite}
@keyframes floatBook{50%{transform:translateY(-11px)}}
@keyframes inspect{0%,100%{transform:translate(0,-6px)}50%{transform:translate(-32px,22px)}}
@keyframes dash{to{stroke-dashoffset:-364}}
@keyframes twinkle{50%{opacity:.36}}
@media(prefers-reduced-motion:reduce){.folio *{animation:none!important}}
</style>
