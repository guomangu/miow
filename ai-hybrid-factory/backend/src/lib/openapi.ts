/**
 * Contrat OpenAPI 3.1.0 deterministe servant de reference unique aux workers IA (Frontend/Tests/QA).
 */
export function buildOpenApiSpec() {
  return {
    openapi: '3.1.0',
    info: {
      title: 'ai-hybrid-factory API',
      version: '1.0.0',
      description: 'API Hono Local-First & Asynchrone (PostgreSQL 16 + PostGIS + BullMQ/Redis)',
    },
    paths: {
      '/health': {
        get: {
          summary: 'Etat sante API, PostgreSQL et Redis',
          responses: { '200': { description: 'Stack operationnelle' }, '503': { description: 'Service degrade' } },
        },
      },
      '/openapi.json': {
        get: {
          summary: 'Contrat OpenAPI machine-readable',
          responses: { '200': { description: 'Specification OpenAPI JSON' } },
        },
      },
      '/api/locations': {
        get: {
          summary: 'Recherche de lieux WGS 84 (cache GeoHash-6 TTL 24h)',
          parameters: [
            { name: 'q', in: 'query', schema: { type: 'string', maxLength: 120 } },
            { name: 'source', in: 'query', schema: { type: 'string', maxLength: 64 } },
            { name: 'lat', in: 'query', schema: { type: 'number', minimum: -90, maximum: 90 } },
            { name: 'lng', in: 'query', schema: { type: 'number', minimum: -180, maximum: 180 } },
            { name: 'radiusKm', in: 'query', schema: { type: 'number', default: 25, minimum: 0.1, maximum: 500 } },
            { name: 'limit', in: 'query', schema: { type: 'integer', default: 50, maximum: 200 } },
            { name: 'offset', in: 'query', schema: { type: 'integer', default: 0 } },
          ],
          responses: { '200': { description: 'Liste paginee ordonnee par distance ou date' }, '400': { description: 'Parametres invalides' } },
        },
      },
      '/api/locations/{source}/{externalId}': {
        get: {
          summary: 'Detail d une entite avec fraicheur du cache',
          parameters: [
            { name: 'source', in: 'path', required: true, schema: { type: 'string' } },
            { name: 'externalId', in: 'path', required: true, schema: { type: 'string' } },
          ],
          responses: { '200': { description: 'Entite trouvee' }, '404': { description: 'Entite absente' } },
        },
      },
      '/api/cache/stats': {
        get: {
          summary: 'Statistiques de cache local et cellules GeoHash-6',
          responses: { '200': { description: 'Compteurs total et spatial' } },
        },
      },
      '/api/cache/purge': {
        post: {
          summary: 'Purge manuelle des entrees expirees du cache spatial',
          responses: { '200': { description: 'Nombre d entrees purgees' }, '401': { description: 'Jeton manquant' }, '429': { description: 'Rate limit' } },
        },
      },
      '/api/harvest/{adapter}': {
        post: {
          summary: 'Enfile un job de collecte asynchrone dans BullMQ (zero HTTP synchrone)',
          parameters: [{ name: 'adapter', in: 'path', required: true, schema: { type: 'string', pattern: '^[a-z0-9][a-z0-9-]{0,63}$' } }],
          requestBody: {
            required: true,
            content: {
              'application/json': {
                schema: { type: 'object', required: ['externalId'], properties: { externalId: { type: 'string' }, parentId: { type: 'string' } } },
              },
            },
          },
          responses: { '202': { description: 'Job accepte en file BullMQ' }, '400': { description: 'JSON ou payload invalide' }, '401': { description: 'Non autorise' }, '429': { description: 'Rate limit' } },
        },
      },
      '/api/harvest/{adapter}/batch': {
        post: {
          summary: 'Enfile un lot (<= 50) de jobs asynchrones dans BullMQ',
          parameters: [{ name: 'adapter', in: 'path', required: true, schema: { type: 'string' } }],
          requestBody: {
            required: true,
            content: {
              'application/json': {
                schema: {
                  type: 'object',
                  required: ['items'],
                  properties: {
                    items: { type: 'array', minItems: 1, maxItems: 50, items: { type: 'object', required: ['externalId'], properties: { externalId: { type: 'string' }, parentId: { type: 'string' } } } },
                  },
                },
              },
            },
          },
          responses: { '202': { description: 'Lot accepte en file BullMQ' }, '400': { description: 'Payload invalide' }, '401': { description: 'Non autorise' }, '429': { description: 'Rate limit' } },
        },
      },
    },
  } as const
}
