<script lang="ts">
  // A live streamer's profile picture in a thin ring: Twitch purple or YouTube red. A letter if there's no picture.
  import { SERVER } from '../lib/api';
  import type { Face } from '../lib/live';

  // src: the picture's full address, when it isn't on this PC's server (the tablet tiles add their token).
  let { face, size, src }: { face: Face; size: number; src?: string } = $props();
  let broken = $state(false);
</script>

<span class="face {face.site}" style:width="{size}px" style:height="{size}px">
  {#if face.avatar && !broken}
    <img src={src ?? SERVER + face.avatar} alt={face.name} width={size} height={size} draggable="false" onerror={() => (broken = true)} />
  {:else}
    <span class="letter">{face.name.slice(0, 1).toUpperCase()}</span>
  {/if}
</span>

<style>
  .face {
    display: block;
    flex: none;
    border-radius: 50%;
    box-shadow:
      0 0 0 1.5px var(--surface),
      0 0 0 3px var(--ring);
  }

  .twitch {
    --ring: #9146ff;
  }

  .youtube {
    --ring: #ff0033;
  }

  img,
  .letter {
    display: block;
    width: 100%;
    height: 100%;
    border-radius: 50%;
    object-fit: cover;
  }

  .letter {
    display: grid;
    place-items: center;
    background: var(--surface-hover);
    color: var(--text);
    font-weight: 600;
  }
</style>
