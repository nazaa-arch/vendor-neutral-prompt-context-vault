import { VaultExplorer } from "@/components/VaultExplorer";
import {
  listVaultEntries,
  readManifest,
  resolveDefaultVaultPath,
} from "@/lib/vault";

export const dynamic = "force-dynamic";

export default async function HomePage() {
  const vaultRoot = await resolveDefaultVaultPath();
  const manifest = await readManifest(vaultRoot);
  const entries = await listVaultEntries(vaultRoot);

  return (
    <>
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>

      <header className="site-header">
        <div className="container header-inner">
          <div>
            <p className="eyebrow">Git + MCP Portable Context</p>
            <h1>{manifest.name}</h1>
            <p className="subtitle">{manifest.description}</p>
          </div>
          <div className="badge-row" aria-label="Supported agent formats">
            <span className="badge">MCP stdio</span>
            <span className="badge">AGENTS.md</span>
            <span className="badge">CLAUDE.md</span>
            <span className="badge">.cursorrules</span>
            <span className="badge">Copilot</span>
          </div>
        </div>
      </header>

      <main id="main-content" tabIndex={-1} className="container">
        <VaultExplorer manifest={manifest} initialEntries={entries} />
      </main>
    </>
  );
}
