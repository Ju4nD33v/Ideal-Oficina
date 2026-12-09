// Comunicação interna entre as telas e o servidor do site.
export class ErroApi extends Error {
  constructor(mensagem, status) { super(mensagem); this.status = status; }
}

let aoExpirar = () => {};
export function definirAoExpirar(fn) { aoExpirar = fn; }

function montarUrl(caminho, params) {
  const url = new URL('/api' + caminho, location.origin);
  Object.entries(params || {}).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') url.searchParams.set(k, v);
  });
  return url;
}

async function requisicao(metodo, caminho, { corpo, params } = {}) {
  let resp;
  try {
    resp = await fetch(montarUrl(caminho, params), {
      method: metodo,
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'IdealOficina' },
      body: corpo !== undefined ? JSON.stringify(corpo) : undefined,
    });
  } catch {
    throw new ErroApi('Sem conexão com o servidor. Verifique sua internet e tente novamente.', 0);
  }
  let dados = null;
  const tipo = resp.headers.get('content-type') || '';
  if (tipo.includes('application/json')) dados = await resp.json();
  if (!resp.ok) {
    if (resp.status === 401 && !caminho.startsWith('/auth/')) aoExpirar();
    const msg = (dados && (typeof dados.detail === 'string' ? dados.detail : 'Dados inválidos.')) ||
      'Não foi possível concluir a operação.';
    throw new ErroApi(msg, resp.status);
  }
  return dados;
}

export const api = {
  get: (c, params) => requisicao('GET', c, { params }),
  post: (c, corpo, params) => requisicao('POST', c, { corpo: corpo ?? {}, params }),
  put: (c, corpo) => requisicao('PUT', c, { corpo }),
  patch: (c, corpo) => requisicao('PATCH', c, { corpo }),
  del: (c) => requisicao('DELETE', c),
  url: (c, params) => montarUrl(c, params).toString(),
};

// Baixa ou abre um arquivo (PDF/Excel) gerado pelo servidor.
export async function baixarArquivo(caminho, params, abrir = false) {
  const resp = await fetch(montarUrl(caminho, params), { credentials: 'same-origin' });
  if (!resp.ok) {
    let msg = 'Não foi possível gerar o arquivo.';
    try { msg = (await resp.json()).detail || msg; } catch { /* ignore */ }
    throw new ErroApi(msg, resp.status);
  }
  const blob = await resp.blob();
  const nome = /filename="([^"]+)"/.exec(resp.headers.get('content-disposition') || '')?.[1] || 'arquivo';
  const url = URL.createObjectURL(blob);
  if (abrir) {
    const janela = window.open(url, '_blank');
    if (janela) { setTimeout(() => URL.revokeObjectURL(url), 60000); return; }
  }
  const a = Object.assign(document.createElement('a'), { href: url, download: nome });
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}
