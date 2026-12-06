// Sağ paneldeki listeler: hazır listeler (G-075) ve kendi listelerim (G-105). G-110'da app.js'den ayrıldı.

import { buildLists, displayCode, userLists, chooseList, listNameError } from './lists.js';
import { fetchWatchlists, saveWatchlist, deleteWatchlist } from './api.js';
import { state } from './state.js';
import { $, span, setStatus, confirmFirst } from './dom.js';

let selectSymbol = () => {}; // setupListPanel verir: listede bir sembole tıklanınca çağrılır

// --- Listeler (G-075 hazır listeler, G-105 kendi listelerim) ---------------------------

const LIST_KEY = 'stratlab.secili_liste';

export function setList(key) {
  const changed = key !== state.list;
  state.list = key;
  try { localStorage.setItem(LIST_KEY, key); } catch { /* tarayıcı saklamaya izin vermiyorsa seçim sadece bu oturumda */ }
  if (changed) renderListChips();
}

function currentList() {
  return state.lists.find((l) => l.key === state.list);
}

/** Kullanıcı listelerini sunucudan yeniden okur; seçili liste silindiyse grafikteki sembole uygun listeye geçer. */
async function reloadUserLists() {
  const apiLists = await fetchWatchlists().catch((error) => {
    setStatus(`Listeler okunamadı: ${error.message}`, true);
    return null;
  });
  if (apiLists) state.lists = [...buildLists(state.symbols), ...userLists(apiLists, state.symbols)];
  setList(chooseList(state.lists, state.list, state.symbol));
  renderListChips();
  renderSymbolList();
}

/** Kullanıcı listesini kaydeder; hata olursa mesaj verir. Her durumda liste sunucudaki hâliyle yeniden çizilir. */
async function storeUserList(name, symbols) {
  try {
    await saveWatchlist(name, symbols);
    return true;
  } catch (error) {
    setStatus(`Liste kaydedilemedi: ${error.message}`, true);
    return false;
  } finally {
    await reloadUserLists();
  }
}

async function createUserList() {
  const input = $('yeni-liste-adi');
  const error = listNameError(input.value, state.lists);
  if (error) {
    setStatus(error, true);
    return;
  }
  const name = input.value.trim();
  try {
    await saveWatchlist(name, []);
  } catch (failure) {
    setStatus(`Liste oluşturulamadı: ${failure.message}`, true);
    return;
  }
  $('yeni-liste-kutusu').hidden = true;
  input.value = '';
  setStatus('');
  state.list = `kullanici:${name}`;
  await reloadUserLists();
}

function setupUserLists() {
  const input = $('yeni-liste-adi');
  input.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') createUserList();
    if (event.key === 'Escape') {
      $('yeni-liste-kutusu').hidden = true;
      input.value = '';
    }
  });
  $('listeye-ekle').addEventListener('click', () => {
    const list = currentList();
    if (!list?.user) return;
    const symbols = list.symbols.map((s) => s.symbol);
    if (symbols.includes(state.symbol)) {
      setStatus(`${displayCode(state.symbol)} zaten listede.`);
      return;
    }
    storeUserList(list.name, [...symbols, state.symbol]);
  });
  $('listeyi-sil').addEventListener('click', async () => {
    const list = currentList();
    if (!list?.user || !confirmFirst($('listeyi-sil'), 'Emin misin?')) return;
    try {
      await deleteWatchlist(list.name);
    } catch (error) {
      setStatus(`Liste silinemedi: ${error.message}`, true);
    }
    await reloadUserLists();
  });
}

export function renderListChips() {
  const group = $('liste-secimi');
  if (!group) return;
  group.replaceChildren();
  for (const list of state.lists) {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = list.label;
    button.setAttribute('aria-pressed', String(list.key === state.list));
    button.addEventListener('click', () => {
      setList(list.key);
      renderListChips();
      renderSymbolList();
    });
    group.append(button);
  }
  const add = document.createElement('button');
  add.type = 'button';
  add.id = 'yeni-liste';
  add.className = 'yeni-liste';
  add.textContent = '+ Liste';
  add.title = 'Yeni liste oluştur';
  add.addEventListener('click', () => {
    $('yeni-liste-kutusu').hidden = false;
    $('yeni-liste-adi').focus();
  });
  group.append(add);
  const editable = Boolean(currentList()?.user);
  $('liste-araclari').hidden = !editable;
  if (!editable && $('listeyi-sil').dataset.onay) confirmFirst($('listeyi-sil')); // bekleyen silme onayı iptal
}

export function renderSymbolList() {
  const ul = $('sembol-listesi');
  if (!ul) return;
  ul.replaceChildren();
  const list = currentList();
  if (list?.user && list.symbols.length === 0) {
    const empty = document.createElement('li');
    empty.className = 'liste-bos';
    empty.textContent = 'Liste boş. Grafikteki sembolü eklemek için "+ Grafikteki sembol"e bas.';
    ul.append(empty);
  }
  for (const item of list?.symbols ?? []) {
    const li = document.createElement('li');
    li.dataset.sembol = item.symbol;
    const button = document.createElement('button');
    button.type = 'button';
    button.title = `${item.symbol} · ${item.name}`;
    button.setAttribute('aria-current', String(item.symbol === state.symbol));
    button.append(span('kod', displayCode(item.symbol)), span('ad', item.name));
    button.addEventListener('click', () => selectSymbol(item.symbol));
    li.append(button);
    if (list.user) {
      const remove = document.createElement('button');
      remove.type = 'button';
      remove.className = 'liste-cikar';
      remove.dataset.cikar = item.symbol;
      remove.textContent = '×';
      remove.title = 'Listeden çıkar';
      remove.addEventListener('click', () => {
        storeUserList(list.name, list.symbols.map((s) => s.symbol).filter((s) => s !== item.symbol));
      });
      li.append(remove);
    }
    ul.append(li);
  }
}

/** Sembol değişince açık liste: içeriyorsa ya da kullanıcı listesiyse aynı kalır, değilse sembolün hazır listesi. */
export function followSymbol(symbol) {
  setList(chooseList(state.lists, state.list, symbol));
}

/** Listeleri (hazır + kullanıcının) yükler, saklı seçimi geri getirir, düğmeleri bağlar ve paneli çizer. */
export async function setupListPanel({ onSelect }) {
  selectSymbol = onSelect;
  const apiLists = await fetchWatchlists().catch(() => []);
  state.lists = [...buildLists(state.symbols), ...userLists(apiLists, state.symbols)];
  try {
    const saved = localStorage.getItem(LIST_KEY);
    if (saved && state.lists.some((l) => l.key === saved)) state.list = saved;
  } catch { /* saklama kapalı: varsayılan liste */ }
  setupUserLists();
  renderListChips();
  renderSymbolList();
}
