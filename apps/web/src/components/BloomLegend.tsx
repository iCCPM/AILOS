import { BLOOM_COLOR_TONES, BLOOM_TONE_LABEL_ZH, type BloomColorTone } from "@ailos/contracts";

export function BloomLegend() {
  return (
    <ul className="bloom-legend" aria-label="Bloom 绿阶色例">
      {BLOOM_COLOR_TONES.map((tone: BloomColorTone) => (
        <li key={tone}>
          <i className={`bloom-swatch tone-${tone}`} aria-hidden />
          <span>{BLOOM_TONE_LABEL_ZH[tone]}</span>
        </li>
      ))}
    </ul>
  );
}
