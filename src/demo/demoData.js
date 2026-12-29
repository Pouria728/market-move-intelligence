// The public demo reads a dated snapshot (public/demo/*.json, written by
// backend/tools/export_demo.py) instead of calling the API.

export const IS_DEMO = import.meta.env.VITE_DEMO === "1";

const files = {};

function load(name) {
  if (!files[name]) {
    files[name] = fetch(`${import.meta.env.BASE_URL}demo/${name}`).then((response) => {
      if (!response.ok) {
        delete files[name];
        throw new Error(`Demo file failed to load: ${name} (${response.status})`);
      }
      return response.json();
    });
    files[name].catch(() => delete files[name]);
  }
  return files[name];
}

export async function demoAnswer(path) {
  const news = path.match(/^\/api\/assets\/(\w+)\/news-impact/);
  if (news) {
    return load(`news-${news[1]}.json`);
  }
  const { answers } = await load("snapshot.json");
  const key = path.split("?")[0];
  // The full site's detail answer is mostly AI text; the demo page needs only
  // the asset's own line.
  const detail = key.match(/^\/api\/assets\/(\w+)\/detail$/);
  if (detail) {
    return answers["/api/dashboard/overview"].find((row) => row.Asset_Symbol === detail[1]);
  }
  if (!(key in answers)) {
    throw new Error(`Not part of the demo: ${key}`);
  }
  return answers[key];
}

export async function demoTakenAt() {
  return (await load("snapshot.json")).takenAt;
}
