import { useState } from "react";
import { Phone, MapPin, Eye, EyeOff } from "lucide-react";

// Illustrative labels only. This never samples the selected media.
export function PrivacyArt() {
  const [masked, setMasked] = useState(false);
  return (
    <figure className="privacy-art">
      <div className="artwork">
        <svg viewBox="0 0 360 300" aria-hidden="true">
          <defs>
            <linearGradient id="case" x2=".3" y2="1">
              <stop stopColor="#446379" />
              <stop offset=".16" stopColor="#223f56" />
              <stop offset="1" stopColor="#0c2339" />
            </linearGradient>
            <linearGradient id="sky" x2="0" y2="1">
              <stop stopColor="#5b91ae" />
              <stop offset=".64" stopColor="#bbefe9" />
              <stop offset="1" stopColor="#38bcae" />
            </linearGradient>
            <linearGradient id="shield" x2=".5" y2="1">
              <stop stopColor="#32e7b3" />
              <stop offset=".52" stopColor="#00ad91" />
              <stop offset="1" stopColor="#006554" />
            </linearGradient>
            <clipPath id="screen">
              <rect x="14" y="14" width="252" height="140" rx="9" />
            </clipPath>
            <pattern
              id="windows"
              width="6"
              height="7"
              patternUnits="userSpaceOnUse"
            >
              <path d="M1 1h2v3H1" fill="#c8fefa" opacity=".5" />
            </pattern>
          </defs>
          <path
            d="M17 150C-6 66 66 55 133 51S260-11 312 52C360 108 291 142 328 203S255 280 194 270C88 255 39 313 34 225Z"
            fill="#8de0d1"
            opacity=".2"
          />
          <g
            transform="translate(36 68) skewY(-6)"
            style={{ filter: "drop-shadow(0 14px 10px #08495b38)" }}
          >
            <rect
              x="-5"
              y="-3"
              width="285"
              height="192"
              rx="18"
              fill="#67889b"
            />
            <rect
              width="280"
              height="190"
              rx="16"
              fill="url(#case)"
              stroke="#284961"
              strokeWidth="2"
            />
            <g clipPath="url(#screen)">
              <rect width="270" height="160" fill="url(#sky)" />
              <circle cx="208" cy="73" r="30" fill="#fff8d7" opacity=".85" />
              <path
                fill="#68b4be"
                d="M0 100Q40 69 107 100T210 91T280 80V160H0Z"
              />
              <g fill="#407f94">
                {[
                  66, 42, 33, 59, 25, 36, 44, 32, 64, 22, 42, 55, 36, 68, 47,
                  43,
                ].map((h, i) => (
                  <g key={i} transform={`translate(${i * 18} ${150 - h})`}>
                    <rect width="16" height={h} />
                    <rect width="16" height={h} fill="url(#windows)" />
                  </g>
                ))}
              </g>
              <g fill="#255474">
                {[66, 92].map((x) => (
                  <g key={x} transform={`translate(${x} 0)`}>
                    <path d="M0 140V79h2V66h2V56h2V48h2L10 30l2 18h2v8h2v10h2v13h2v61Z" />
                    <path
                      stroke="#86c9cb"
                      strokeWidth="12"
                      strokeDasharray="2 3"
                      d="M10 59v72"
                    />
                  </g>
                ))}
                <path d="M83 92h13v5H83Z" />
              </g>
              <path fill="#133f55" d="M0 128Q60 116 119 134T270 119V160H0Z" />
              <path fill="#fff" opacity=".09" d="M0 0H170L78 161H0Z" />
              <path
                d="M48 33H33v15M232 33h15v15M33 120v15h15m184 0h15v-15"
                stroke="#fff"
                strokeWidth="4"
                fill="none"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
              <circle cx="140" cy="84" r="33" fill="#0d3349" opacity=".75" />
              <path
                d="M132 70v28l22-14Z"
                fill="white"
                stroke="white"
                strokeLinejoin="round"
                strokeWidth="3"
              />
            </g>
            <path d="M20 166v12l10-6Z" fill="white" />
            <path
              d="M45 172h196"
              stroke="#618193"
              strokeWidth="4"
              strokeLinecap="round"
            />
            <path
              d="M45 172h76"
              stroke="#5ae8d2"
              strokeWidth="4"
              strokeLinecap="round"
            />
            <circle cx="121" cy="172" r="5" fill="white" />
          </g>
          <g
            transform="translate(240 137)"
            style={{ filter: "drop-shadow(0 8px 6px #005a6155)" }}
          >
            <path
              d="M46 0Q66 13 91 16C91 65 82 83 46 102C10 83 1 65 1 16Q26 13 46 0Z"
              fill="#baffee"
              stroke="white"
              strokeWidth="3"
            />
            <path
              d="M46 8Q64 20 83 22C83 61 76 76 46 93C16 76 9 61 9 22Q28 20 46 8Z"
              fill="url(#shield)"
            />
            <path
              d="M46 8Q64 20 83 22C83 61 76 76 46 93Z"
              fill="#006256"
              opacity=".22"
            />
            <rect x="29" y="43" width="34" height="26" rx="6" fill="white" />
            <path
              d="M36 44V38a10 10 0 0 1 20 0v6"
              fill="none"
              stroke="white"
              strokeWidth="5"
            />
            <circle cx="46" cy="54" r="4" fill="#008a76" />
            <path d="M46 54v8" stroke="#008a76" strokeWidth="4" />
          </g>
        </svg>
        <span>
          <Phone size={16} />
          <b>{masked ? "••• •• ••• ••••" : "+60 1X 234 5678"}</b>
        </span>
        <span>
          <MapPin size={16} />
          <b>{masked ? "••••• ••••••, ••" : "Jalan Contoh, KL"}</b>
        </span>
      </div>
      <figcaption>
        <button
          type="button"
          aria-pressed={masked}
          onClick={() => setMasked(!masked)}
        >
          {masked ? <Eye /> : <EyeOff />}
          {masked ? "Show original example" : "Preview masked example"}
        </button>
      </figcaption>
    </figure>
  );
}
