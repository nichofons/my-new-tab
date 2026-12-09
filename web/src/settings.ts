import { mount } from 'svelte';
import './app.css';
import './settings/settings.css';
import Settings from './settings/Settings.svelte';

export default mount(Settings, { target: document.getElementById('app')! });
