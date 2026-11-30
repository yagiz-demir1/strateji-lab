// Gösterge arayüz mantığı (G-081): etiketleme ve bölme yerleşimi.

/**
 * Göstergenin adını ve parametrelerini kullanıcı dostu bir etikete dönüştürür.
 */
export function indicatorLabel(def, params) {
  if (!def) return '';
  const title = def.title || def.name.toUpperCase();
  if (!params || !def.param_specs) return title;
  const keys = Object.keys(def.param_specs);
  const values = keys.map((k) => params[k]).filter((v) => v !== undefined);
  if (values.length === 0) return title;
  return `${title} (${values.join(', ')})`;
}

/**
 * Seçili göstergelerin hangi bölmede (pane) çizileceğini hesaplar.
 */
export function paneLayout(selected) {
  const layout = new Map();
  let panelCount = 0;
  if (Array.isArray(selected)) {
    for (const ind of selected) {
      if (ind.def?.display === 'panel') {
        panelCount++;
        layout.set(ind.id, panelCount);
      } else {
        layout.set(ind.id, 0);
      }
    }
  }
  return {
    layout,
    totalPanes: 1 + panelCount,
    panelCount,
  };
}
