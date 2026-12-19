import { mount } from 'svelte';
import Tablet from './Tablet.svelte';

export default mount(Tablet, { target: document.getElementById('app')! });
