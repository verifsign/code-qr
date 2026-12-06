export function b64urlEncode(str){
  const b64 = Buffer.from(str, 'utf8').toString('base64');
  return b64.replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/g, '');
}

export function b64urlDecode(s){
  let norm = s.replace(/-/g, '+').replace(/_/g, '/');
  while(norm.length % 4) norm += '=';
  return Buffer.from(norm, 'base64').toString('utf8');
}

export function esc(x){
  return String(x == null ? '' : x)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

export function encodePayload(obj){
  return b64urlEncode(JSON.stringify(obj));
}

export function decodePayload(encoded){
  return JSON.parse(b64urlDecode(encoded));
}

export function normalizePayload(raw) {
  if (!raw || typeof raw !== 'object') return raw;
  if (raw.id) return raw;
  if (raw.env) {
    return {
      id: raw.env,
      org: raw.org || '',
      beneficiaire: raw.stag || '',
      statut: raw.seal ? 'Terminé' : (raw.statut || ''),
      scelleLe: raw.seal || '',
      sigs: raw.sigs || [],
      doc: raw.doc || '',
      sha: raw.sha || undefined,
    };
  }
  return raw;
}

export function buildLegacyHashPayload(env, stag, org, sigs, seal, extra = {}) {
  return { env, stag, org, sigs: sigs || [], ...(seal ? { seal } : {}), ...extra };
}

export function buildLegacyHashUrl(baseUrl, payload) {
  return buildVerificationUrl(baseUrl, payload, 'hash');
}

export function buildVerificationUrl(baseUrl, data, mode = 'id'){
  const root = baseUrl.replace(/\/?$/, '/');
  if(mode === 'hash'){
    return root + '#d=' + encodePayload(data);
  }
  if(!data.id) throw new Error('data.id is required for id mode');
  return root + '?id=' + encodeURIComponent(data.id);
}

export function isPayloadComplete(data){
  if (!data) return false;
  const seal = data.scelleLe || data.seal;
  const statut = data.statut || data.status || '';
  return Boolean(seal || /termin/i.test(statut));
}

export function getVerificationState(data, options = {}){
  const trusted = options.trusted !== false;
  if (!trusted) {
    return {
      trusted: false,
      complete: false,
      label: 'Données QR non vérifiées',
      message: 'Ces informations sont embarquées dans l’URL et ne prouvent pas seules que le document existe dans le registre de vérification.'
    };
  }
  if (isPayloadComplete(data)) {
    return {
      trusted: true,
      complete: true,
      label: 'Signature vérifiée — Enveloppe terminée',
      message: ''
    };
  }
  return { trusted: true, complete: false, label: '', message: '' };
}

export function trimApiBase(apiBase){
  return String(apiBase).replace(/\/?$/, '');
}

function isHttpUrl(url){
  return url.protocol === 'http:' || url.protocol === 'https:';
}

function isLoopbackHostname(hostname){
  const host = String(hostname || '').toLowerCase().replace(/^\[|\]$/g, '');
  return host === 'localhost' || host === '::1' || /^127(?:\.\d{1,3}){3}$/.test(host);
}

function isLoopbackUrl(url){
  return isHttpUrl(url) && isLoopbackHostname(url.hostname);
}

export function getTrustedQueryApiBase(apiBase, pageHref){
  if(!apiBase) return null;

  let pageUrl;
  let apiUrl;
  try{
    pageUrl = new URL(pageHref);
    apiUrl = new URL(apiBase, pageUrl);
  }catch{
    return null;
  }

  if(!isHttpUrl(pageUrl) || !isHttpUrl(apiUrl)) return null;
  if(apiUrl.origin === pageUrl.origin) return trimApiBase(apiUrl.href);
  if(isLoopbackUrl(pageUrl) && isLoopbackUrl(apiUrl)) return trimApiBase(apiUrl.href);
  return null;
}

export function mapSignataire(s){
  return {
    n: s.nom || s.n || s.name,
    r: s.role || s.r || '',
    d: s.signeLe || s.dateHeureEnregistree || s.d || s.signedAt || '',
    e: s.email || s.e || undefined,
    ip: s.ip || undefined
  };
}

export function buildEnvelopePayload(crm){
  return {
    id: crm.id || crm.envelopeId,
    org: crm.organisme || crm.org,
    doc: crm.intituleDocument || crm.doc || crm.document,
    statut: crm.statut || crm.status,
    beneficiaire: crm.beneficiaire || crm.stagiaire || crm.trainee,
    creeLe: crm.creeLe || crm.createdAt,
    sha: crm.hashPdf || crm.sha || crm.sha256 || undefined,
    sigs: (crm.signataires || crm.sigs || []).map(mapSignataire)
  };
}
