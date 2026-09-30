import { Container } from '@cloudflare/containers';
import { env } from 'cloudflare:workers';
import { backendEnvironment, handleApiRequest } from './gateway.mjs';

export class ClearRouteApi extends Container {
  defaultPort = 8080;
  sleepAfter = '5m';
  enableInternet = true;
  envVars = backendEnvironment(env);
}

export default { fetch: handleApiRequest };
