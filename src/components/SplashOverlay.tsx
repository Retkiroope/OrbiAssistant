import React, { useEffect, useState } from 'react';
import type { LangCode } from '../types';
import { tr } from '../lib/lang';
import { OrbiOrb } from './OrbiOrb';

interface SplashOverlayProps {
  lang: LangCode;
  reducedMotion: boolean;
  onDone: () => void;
}

export const SplashOverlay: React.FC<SplashOverlayProps> = ({
  lang,
  reducedMotion,
  onDone,
}) => {
  const [stage, setStage] = useState<0 | 1 | 2>(0);
  const [exiting, setExiting] = useState(false);

  useEffect(() => {
    if (reducedMotion) {
      const t = window.setTimeout(onDone, 180);
      return () => window.clearTimeout(t);
    }

    const t1 = window.setTimeout(() => setStage(1), 240);
    const t2 = window.setTimeout(() => setStage(2), 560);
    const t3 = window.setTimeout(() => setExiting(true), 780);
    const t4 = window.setTimeout(onDone, 1100);

    return () => {
      window.clearTimeout(t1);
      window.clearTimeout(t2);
      window.clearTimeout(t3);
      window.clearTimeout(t4);
    };
  }, [reducedMotion, onDone]);

  const statusText =
    stage === 0
      ? tr(lang, 'Starting…', 'Käynnistetään…')
      : stage === 1
        ? tr(lang, 'Loading voice & commands…', 'Ladataan puhe ja komennot…')
        : tr(lang, 'Ready', 'Valmis');

  const progressPct = stage === 0 ? 32 : stage === 1 ? 76 : 100;

  return (
    <div
      aria-label="Orbi starting"
      className={`fixed inset-0 z-50 bg-[#0A0B0E] flex items-center justify-center transition-opacity duration-300 ${
        exiting ? 'opacity-0 pointer-events-none' : 'opacity-100'
      }`}
    >
      <div
        className={`w-[300px] bg-[#12141A] border border-[#1E222D] rounded-[22px] px-6 py-7 flex flex-col items-center gap-3 shadow-2xl transition-all duration-300 ${
          exiting ? 'scale-95 opacity-0' : 'scale-100 opacity-100'
        }`}
      >
        <OrbiOrb
          state={stage === 2 ? 'idle' : 'thinking'}
          size={72}
          audioLevel={0}
          reducedMotion={reducedMotion}
          glowIntensity={1.05}
          interactive={false}
        />

        <div className="flex flex-col items-center gap-1">
          <div className="text-[18px] font-extrabold tracking-[2.4px] text-[#F1F3F7]">
            ORBI
          </div>
          <div className="text-[12px] font-medium text-[#969EAE] h-[18px]">
            {statusText}
          </div>
        </div>

        <div className="w-full h-[3px] bg-[#191C24] rounded-full overflow-hidden mt-1">
          <div
            className="h-full bg-[#B8FF00] rounded-full transition-all duration-300 ease-out"
            style={{ width: `${progressPct}%` }}
          />
        </div>
      </div>
    </div>
  );
};
