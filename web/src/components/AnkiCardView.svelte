<script lang="ts">
  // One Anki card's question or answer, styled by its own note type. It renders in a shadow DOM, so the card's CSS
  // (".card { font-size: 44px }", "img { ... }") can't touch the page and the page's can't touch the card. The HTML
  // was cleaned on the server (no scripts or event handlers); images come from Anki's media folder via the server.
  import { SERVER } from '../lib/api';

  let { html, css }: { html: string; css: string } = $props();

  // Anki's night-mode classes, so note types with a dark style use it. Cards are made for a whole window, so
  // they're scaled down to fit the card.
  const BASE = `
    :host { display: block; }
    .card { zoom: 0.55; overflow-wrap: anywhere; }
    img { max-width: 100% !important; height: auto; }
  `;

  function render(node: HTMLElement, value: { html: string; css: string }) {
    const root = node.shadowRoot ?? node.attachShadow({ mode: 'open' });
    function draw({ html, css }: { html: string; css: string }) {
      const style = document.createElement('style');
      style.textContent = BASE + css; // as text: a "</style>" in the CSS can't turn into HTML
      const night = document.createElement('div');
      night.className = 'nightMode night_mode';
      const card = document.createElement('div');
      card.className = 'card';
      card.innerHTML = html;
      for (const img of card.querySelectorAll('img[src]')) {
        const src = img.getAttribute('src') ?? '';
        if (!/^(https?:|data:)/i.test(src)) img.setAttribute('src', `${SERVER}/api/anki/media/${encodeURIComponent(src)}`);
      }
      night.append(card);
      root.replaceChildren(style, night);
    }
    draw(value);
    return { update: draw };
  }
</script>

<div class="view" use:render={{ html, css }}></div>

<style>
  .view {
    min-height: 100%;
  }
</style>
