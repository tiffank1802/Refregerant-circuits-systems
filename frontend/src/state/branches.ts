/**
 * Découpage du circuit en branches, par parcours du graphe (jamais par
 * nom) : une branche est un chemin maximal de connexions dont les
 * composants internes ont exactement une entrée et une sortie. Les
 * points de branchement (degré != 1/1) ouvrent/ferment les branches ;
 * les boucles pures sans point de branchement forment une branche
 * unique parcourue dans l'ordre du graphe. L'ordre des branches et
 * des connexions suit l'ordre du modèle — déterministe.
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

export function computeBranches(connections: readonly BranchConnection[]): CircuitBranch[] {
  const byId = new Map<string, BranchConnection>();
  const componentOrder: string[] = [];
  const seenComponents = new Set<string>();
  const outByComponent = new Map<string, BranchConnection[]>();
  const inCount = new Map<string, number>();
  for (const conn of connections) {
    byId.set(conn.id, conn);
    for (const comp of [conn.fromComponent, conn.toComponent]) {
      if (!seenComponents.has(comp)) {
        seenComponents.add(comp);
        componentOrder.push(comp);
      }
    }
    const outs = outByComponent.get(conn.fromComponent) ?? [];
    outs.push(conn);
    outByComponent.set(conn.fromComponent, outs);
    inCount.set(conn.toComponent, (inCount.get(conn.toComponent) ?? 0) + 1);
  }

  const branchPoints = new Set(
    componentOrder.filter(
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

  for (const comp of componentOrder) {
    if (!branchPoints.has(comp)) continue;
    for (const conn of outByComponent.get(comp) ?? []) {
      if (!visited.has(conn.id)) walk(conn.id);
    }
  }
  for (const conn of connections) {
    if (!visited.has(conn.id)) walk(conn.id);
  }
  return branches;
}
