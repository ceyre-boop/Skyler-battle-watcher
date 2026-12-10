// Where the battles list comes from.
// On this Mac (localhost / file) it's site/battles.json, written by log_battles.py.
// Anywhere else (the public Vercel page) it's the Supabase feed the logger pushes to.
// The key below is Supabase's *publishable* key: public by design, read-only here.
const FEED_URL = "https://kvnvopieewlozpzriggu.supabase.co/rest/v1/skyler_battle_feed?id=eq.1&select=data";
const FEED_KEY = "sb_publishable_ulxY26MDDxbCdDFmaJRDOA_ghf31Tdq";
const IS_LOCAL = ["localhost", "127.0.0.1", "[::1]", ""].includes(location.hostname);

// Resolves to the battles array as JSON text (stable, for change detection).
async function fetchBattlesText(){
  if(IS_LOCAL){
    const r = await fetch("battles.json?t=" + Date.now(), {cache:"no-store"});
    if(!r.ok) throw new Error(r.status);
    return await r.text();
  }
  const r = await fetch(FEED_URL, {cache:"no-store", headers:{
    apikey: FEED_KEY, Accept: "application/vnd.pgrst.object+json"}});
  if(!r.ok) throw new Error(r.status);
  return JSON.stringify((await r.json()).data);
}
