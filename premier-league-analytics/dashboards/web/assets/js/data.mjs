const manifestUrl = new URL("../../data/manifest.json", import.meta.url);
const cache = new Map();

async function getJson(url, cacheMode) {
  const response = await fetch(url, { cache: cacheMode });
  if (!response.ok) throw new Error(`Data request failed (HTTP ${response.status}).`);
  return response.json();
}

export async function readManifest() {
  const manifest = await getJson(manifestUrl, "no-cache");
  if (
    manifest?.schema_version !== 1
    || !/^[a-f0-9]{64}$/.test(manifest.release_id)
    || !Array.isArray(manifest.seasons)
    || !manifest.seasons.length
    || manifest.seasons.some((season) => (
      !/^[0-9]{4}-[0-9]{2}$/.test(season?.season_id)
      || season.data !== `releases/${manifest.release_id}/seasons/${season.season_id}.json`
    ))
  ) throw new Error("The dashboard data manifest is missing or uses an unsupported version.");
  return {
    ...manifest,
    seasons: [...manifest.seasons].sort((a, b) => a.season_id.localeCompare(b.season_id)),
  };
}

export function readSeason(season) {
  if (!cache.has(season.data)) {
    const pending = getJson(new URL(season.data, manifestUrl), "force-cache")
      .then((data) => {
        if (
          data?.schema_version !== 1 || data.season_id !== season.season_id
          || !Array.isArray(data.fixtures) || !Array.isArray(data.standings)
        ) throw new Error("The selected season has an unsupported data file.");
        return data;
      })
      .catch((error) => {
        cache.delete(season.data);
        throw error;
      });
    cache.set(season.data, pending);
  }
  return cache.get(season.data);
}
