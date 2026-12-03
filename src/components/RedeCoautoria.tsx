"use client";

import { useMemo, useRef, useState, type ReactNode } from "react";
import type { Idioma } from "@/lib/i18n/rotas";
import { rotulos } from "@/lib/i18n/rotulos";
import type { PeriodoRede, Rede } from "@/lib/rede";
import Paginacao, { usePaginacao } from "./Paginacao";

type Props = {
  idioma: Idioma;
  rede: Rede;
  /** Período mostrado (escolhido fora, no mesmo seletor do mapa). */
  periodo: PeriodoRede;
  /** Período para as frases ("2025"); `null` = todos os anos. */
  rotuloPeriodo: string | null;
  /** Pílulas de período, desenhadas abaixo da legenda (opcional). */
  seletor?: ReactNode;
  /** Título e explicação próprios (padrão: os da rede geral do INTERAS). */
  titulo?: string;
  explicacao?: string;
  /** Pessoa em destaque (rede do perfil: a pessoa do centro). */
  centro?: string;
};

const arredondar = (n: number) => Math.round(n * 10) / 10;
/** Espessura da linha: cresce com o número de artigos em comum, com limite. */
const espessura = (peso: number) => arredondar(Math.min(1 + (peso - 1) * 0.6, 9));

/**
 * Rede de coautoria: bolinha = membro (tamanho = publicações), linha = artigos em comum.
 * Passar o mouse numa pessoa realça as conexões dela. As posições são as mesmas em todos
 * os períodos, para facilitar a comparação.
 */
export default function RedeCoautoria({ idioma, rede, periodo, rotuloPeriodo, seletor, titulo, explicacao, centro }: Props) {
  const r = rotulos(idioma).rede;
  const [ativo, setAtivo] = useState<string | null>(null);
  const porSlug = useMemo(() => new Map(rede.nos.map((n) => [n.slug, n])), [rede.nos]);
  const nosVisiveis = rede.nos.filter((n) => periodo.publicacoes[n.slug] !== undefined);
  const vizinhos = useMemo(() => {
    if (!ativo) return null;
    const v = new Set([ativo]);
    for (const a of periodo.arestas) {
      if (a.a === ativo) v.add(a.b);
      if (a.b === ativo) v.add(a.a);
    }
    return v;
  }, [ativo, periodo.arestas]);
  const paresOrdenados = useMemo(() => [...periodo.arestas].sort((x, y) => y.peso - x.peso || x.a.localeCompare(y.a)), [periodo.arestas]);
  // Tabela de pares paginada; volta para a página 1 ao trocar de período
  const tabela = useRef<HTMLDetailsElement>(null);
  const pares = usePaginacao(paresOrdenados, rotuloPeriodo ?? "", () => tabela.current?.scrollIntoView({ behavior: "smooth", block: "start" }));

  return (
    <figure className="rede-coautoria">
      <figcaption className="rede-coautoria__cabecalho">
        <span className="rede-coautoria__titulo">{titulo ?? r.titulo}</span>
        <span className="rede-coautoria__legenda">
          <span className="rede-coautoria__explicacao">{explicacao ?? r.explicacao}</span>
        </span>
      </figcaption>

      {seletor}

      <div className="rede-coautoria__rolagem">
        <svg
          className="rede-coautoria__svg"
          viewBox={`0 0 ${rede.largura} ${rede.altura}`}
          role="img"
          aria-label={r.descricao(rotuloPeriodo, nosVisiveis.length, periodo.arestas.length)}
          onMouseLeave={() => setAtivo(null)}
        >
          <g className="rede-coautoria__arestas">
            {periodo.arestas.map((a) => {
              const n1 = porSlug.get(a.a);
              const n2 = porSlug.get(a.b);
              if (!n1 || !n2) return null;
              // O estado vai em cada elemento (e não só no <svg>): o Safari nem sempre
              // redesenha partes de um SVG quando muda apenas a classe de um ancestral
              const estado = ativo === null ? "" : a.a === ativo || a.b === ativo ? " rede-coautoria__aresta--ativa" : " rede-coautoria__aresta--apagada";
              return (
                <line
                  key={`${a.a}|${a.b}`}
                  className={`rede-coautoria__aresta${estado}`}
                  x1={arredondar(n1.x)}
                  y1={arredondar(n1.y)}
                  x2={arredondar(n2.x)}
                  y2={arredondar(n2.y)}
                  strokeWidth={espessura(a.peso)}
                />
              );
            })}
          </g>
          <g className="rede-coautoria__nos">
            {nosVisiveis.map((n) => {
              const publicacoes = periodo.publicacoes[n.slug];
              const raio = periodo.raios[n.slug];
              const estado = vizinhos === null ? "" : vizinhos.has(n.slug) ? " rede-coautoria__no--ativo" : " rede-coautoria__no--apagado";
              const destaque = n.slug === centro ? " rede-coautoria__no--centro" : "";
              return (
                <g
                  key={n.slug}
                  className={`rede-coautoria__no rede-coautoria__no--${n.grupo}${destaque}${estado}`}
                  onMouseEnter={() => setAtivo(n.slug)}
                  onClick={() => setAtivo(n.slug)}
                >
                  <title>{`${n.nome} · ${r[n.grupo]} · ${r.publicacoes(publicacoes)}`}</title>
                  <circle cx={arredondar(n.x)} cy={arredondar(n.y)} r={arredondar(raio)} />
                  <text x={arredondar(n.rotuloX ?? n.x)} y={arredondar(n.rotuloY ?? n.y - raio - 6)} textAnchor={n.ancora ?? "middle"}>
                    {n.rotulo}
                  </text>
                </g>
              );
            })}
          </g>
        </svg>
      </div>

      {periodo.isolados.length > 0 && (
        <p className="rede-coautoria__nota">{r.isolados(rotuloPeriodo, periodo.isolados.map((i) => i.nome).join(", "))}</p>
      )}

      {periodo.arestas.length > 0 && (
        <details ref={tabela} className="rede-coautoria__tabela">
          <summary>{r.verTabela(periodo.arestas.length)}</summary>
          <div className="tabela-alunos__rolagem">
            <table className="tabela-alunos tabela-alunos--resumo">
              <thead>
                <tr>
                  <th scope="col">{r.membro}</th>
                  <th scope="col">{r.membro}</th>
                  <th scope="col" className="tabela-alunos__numero">
                    {r.artigosJuntos}
                  </th>
                </tr>
              </thead>
              <tbody>
                {pares.daPagina.map((a) => (
                  <tr key={`${a.a}|${a.b}`}>
                    <td>{porSlug.get(a.a)?.nome}</td>
                    <td>{porSlug.get(a.b)?.nome}</td>
                    <td className="tabela-alunos__numero">{a.peso}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {paresOrdenados.length > 0 && (
            <Paginacao
              idioma={idioma}
              pagina={pares.pagina}
              totalPaginas={pares.totalPaginas}
              porPagina={pares.porPagina}
              aoMudarPagina={pares.irPara}
              aoMudarPorPagina={pares.setPorPagina}
              rotuloPorPagina={r.porPagina}
              rotuloPaginas={r.paginas}
            />
          )}
        </details>
      )}
    </figure>
  );
}
