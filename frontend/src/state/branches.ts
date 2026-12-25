/**
 * Découpage du circuit en branches, par parcours du graphe (jamais par
 * nom) : une branche est un chemin maximal de connexions dont les
 * composants internes ont exactement une entrée et une sortie. Les
 * points de branchement (degré != 1/1) ouvrent/ferment les branches.
 *
 * L'ordre suit toujours le sens des connexions (from -> to) et ne
 * dépend jamais de l'ordre d'entrée du modèle :
 * - branche ouverte ou boucle ancrée sur un point de branchement :
 *   départ sur la connexion sortante du point de branchement, la
 *   connexion qui referme la boucle (« cycle closer ») tombe alors en
 *   dernier ;
 * - boucle libre (cycle pur, sans point de branchement) : départ sur
 *   l'aspiration du compresseur/pompe contenue dans la boucle (plus
 *   petit id si plusieurs), sinon sur la plus petite connexion de la
 *   boucle — dans tous les cas la connexion de fermeture
 *   (« cycle closer ») est la dernière.
 * Les branches sont enfin triées par identifiant de première
 * connexion : le résultat est invariant par permutation de l'entrée.
 */

export interface BranchConnection {
  id: string;
  fromComponent: string;
  toComponent: string;
}

export interface CircuitBranch {
  /** Première connexion de la branche (identifiant stable). */
  id: string;
  connectionIds: string[];
}

/** Type de composant dont l'entrée est une aspiration (compresseur, pompe). */
function isSuctionComponentType(type: string): boolean {
  return /compressor|pump/i.test(type);
}

export function computeBranches(
  connections: readonly BranchConnection[],
  components: readonly { id: string; type: string }[] = [],
): CircuitBranch[] {
  const suctionComponents = new Set(
    components.filter((c) => isSuctionComponentType(c.type)).map((c) => c.id),
  );
  const byId = new Map<string, BranchConnection>();
  const outByComponent = new Map<string, BranchConnection[]>();
  const inCount = new Map<string, number>();
  const componentIds = new Set<string>();
  for (const conn of connections) {
    byId.set(conn.id, conn);
    componentIds.add(conn.fromComponent);
    componentIds.add(conn.toComponent);
    const outs = outByComponent.get(conn.fromComponent) ?? [];
    outs.push(conn);
    outByComponent.set(conn.fromComponent, outs);
    inCount.set(conn.toComponent, (inCount.get(conn.toComponent) ?? 0) + 1);
  }
  for (const outs of outByComponent.values()) {
    outs.sort((a, b) => a.id.localeCompare(b.id));
  }
  const branchPoints = new Set(
    [...componentIds].filter(
      (comp) => (inCount.get(comp) ?? 0) !== 1 || (outByComponent.get(comp) ?? []).length !== 1,
    ),
  );

  const visited = new Set<string>();
  const branches: CircuitBranch[] = [];
  const walk = (startId: string): void => {
    const ids: string[] = [];
    let current = byId.get(startId)!;
    for (;;) {
      ids.push(current.id);
      visited.add(current.id);
      const end = current.toComponent;
      if (branchPoints.has(end)) break;
      const nexts = outByComponent.get(end) ?? [];
      if (nexts.length !== 1) break;
      const next = nexts[0]!;
      if (visited.has(next.id)) break;
      current = next;
    }
    branches.push({ id: ids[0]!, connectionIds: ids });
  };

  // Départs depuis les points de branchement, dans le sens des
  // connexions : une boucle ancrée est parcourue depuis son point de
  // branchement et sa connexion de fermeture (« cycle closer ») tombe
  // naturellement en dernier.
  for (const comp of [...branchPoints].sort((a, b) => a.localeCompare(b))) {
    for (const conn of outByComponent.get(comp) ?? []) {
      if (!visited.has(conn.id)) walk(conn.id);
    }
  }

  // Boucles libres restantes (cycles purs) : collecte dans le sens des
  // connexions, puis rotation déterministe — départ sur l'aspiration
  // compresseur/pompe si la boucle en contient une, sinon la première
  // connexion rencontrée (plus petit id, les connexions restantes
  // étant parcourues triées).
  const sortedConnections = [...connections].sort((a, b) => a.id.localeCompare(b.id));
  for (const start of sortedConnections) {
    if (visited.has(start.id)) continue;
    const cycle: BranchConnection[] = [];
    let current: BranchConnection | undefined = start;
    while (current !== undefined) {
      cycle.push(current);
      visited.add(current.id);
      const nexts: BranchConnection[] = outByComponent.get(current.toComponent) ?? [];
      const next: BranchConnection | undefined = nexts.length === 1 ? nexts[0]! : undefined;
      current =
        next === undefined || next.id === start.id || visited.has(next.id) ? undefined : next;
    }
    let startIndex = 0;
    const suctionCandidates = cycle.filter((conn) => suctionComponents.has(conn.toComponent));
    if (suctionCandidates.length > 0) {
      const chosen = suctionCandidates.reduce((best, conn) =>
        conn.id.localeCompare(best.id) < 0 ? conn : best,
      );
      startIndex = cycle.findIndex((conn) => conn.id === chosen.id);
    }
    const connectionIds = [...cycle.slice(startIndex), ...cycle.slice(0, startIndex)].map(
      (conn) => conn.id,
    );
    branches.push({ id: connectionIds[0]!, connectionIds });
  }

  branches.sort((a, b) => a.id.localeCompare(b.id));
  return branches;
}
