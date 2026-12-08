import { mount } from 'svelte';
import './app.css';
import App from './App.svelte';
import { connection } from './lib/connection.svelte';

const app = mount(App, { target: document.getElementById('app')! });
connection.start();

export default app;
