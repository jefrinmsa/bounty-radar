const endpoint = 'https://api.github.com/repos/jefrinmsa/bounty-radar/actions/workflows/radar.yml/dispatches';

export default {
  async scheduled(event, env) {
    const stamp = new Date(event.scheduledTime).toISOString();
    if (!env.RADAR_DISPATCH_TOKEN) {
      console.warn('Awaiting configuration', stamp);
      return;
    }
    const response = await fetch(endpoint, {
      method: 'POST',
      redirect: 'manual',
      headers: {
        Authorization: 'Bearer ' + env.RADAR_DISPATCH_TOKEN.trim(),
        Accept: 'application/vnd.github+json',
        'User-Agent': 'bounty-radar-clock',
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({ref:'main', inputs:{cloudflare_tick:stamp}})
    });
    if (!response.ok) throw new Error('Dispatch failed: HTTP ' + response.status);
    console.log('Dispatch accepted', stamp, response.status);
  }
};
