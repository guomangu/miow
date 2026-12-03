import { useState } from 'react'
import { ScrollView, Text, TextInput, View } from 'react-native'
import { AtomicActionCard } from '../components/AtomicActionCard'
import { Theme } from '../constants/theme'
import { emitAgentEvent, type AgentActionStatus } from '../lib/agent-events'
import { API_BASE_URL } from '../lib/config'
import { enqueueOfflineAction, flushOfflineQueue } from '../lib/offline-queue'

export default function HomeScreen() {
  const [query, setQuery] = useState('')
  const [searchStatus, setSearchStatus] = useState<AgentActionStatus>('idle')
  const [searchInfo, setSearchInfo] = useState('Pret pour requete locale PostgreSQL/GeoHash-6.')
  const [harvestStatus, setHarvestStatus] = useState<AgentActionStatus>('idle')
  const [harvestInfo, setHarvestInfo] = useState('Pipeline asynchrone BullMQ (202 Accepted).')

  async function runLocationSearch() {
    setSearchStatus('loading')
    emitAgentEvent('search-locations', 'loading', 'locations', 'Recherche en cours')
    try {
      const qs = query.trim() ? `?q=${encodeURIComponent(query.trim())}` : ''
      const res = await fetch(`${API_BASE_URL}/api/locations${qs}`)
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const data = (await res.json()) as { total?: number; cacheHit?: boolean }
      const msg = `${data.total ?? 0} lieu(x) trouves (${data.cacheHit ? 'cache GeoHash-6' : 'PostGIS live'}).`
      setSearchStatus('success')
      setSearchInfo(msg)
      emitAgentEvent('search-locations', 'success', 'locations', msg)
    } catch (err) {
      const msg = `API indisponible : ${err instanceof Error ? err.message : 'erreur reseau'}`
      setSearchStatus('error')
      setSearchInfo(msg)
      emitAgentEvent('search-locations', 'error', 'locations', msg)
    }
  }

  async function triggerHarvest() {
    setHarvestStatus('loading')
    emitAgentEvent('enqueue-harvest', 'loading', 'example', 'Envoi BullMQ')
    const url = `${API_BASE_URL}/api/harvest/example`
    const payload = { externalId: 'example-place-001' }
    try {
      await flushOfflineQueue()
      const res = await fetch(url, {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify(payload),
      })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const data = (await res.json()) as { jobId?: string }
      const msg = `Job accepte (202) : ${data.jobId ?? 'ok'}`
      setHarvestStatus('success')
      setHarvestInfo(msg)
      emitAgentEvent('enqueue-harvest', 'success', 'example', msg)
    } catch {
      const queued = enqueueOfflineAction(url, 'POST', payload)
      const msg = `Hors-ligne : action mise en file locale (${queued.length} en attente).`
      setHarvestStatus('queued')
      setHarvestInfo(msg)
      emitAgentEvent('enqueue-harvest', 'queued', 'example', msg)
    }
  }

  return (
    <ScrollView style={{ flex: 1, backgroundColor: Theme.colors.canvas }} contentContainerStyle={{ padding: Theme.spacing.lg, alignItems: 'center' }}>
      <View style={{ width: '100%', maxWidth: 560, gap: Theme.spacing.md }}>
        <View style={{ padding: Theme.spacing.md, borderRadius: Theme.radius.lg, backgroundColor: Theme.colors.surface, borderWidth: 1, borderColor: Theme.colors.surfaceBorder }}>
          <Text style={{ fontSize: 24, fontWeight: '700', color: Theme.colors.textPrimary }}>Universal Stack Hybrid Factory</Text>
          <Text style={{ fontSize: 14, color: Theme.colors.textSecondary, marginTop: 4 }}>API cible : {API_BASE_URL}</Text>
        </View>
        <AtomicActionCard title="Recherche Locale" subtitle="Lecture directe PostgreSQL + cache GeoHash-6" actionName="search-locations" contextId="locations" buttonLabel="Rechercher" status={searchStatus} feedbackText={searchInfo} onSubmit={runLocationSearch}>
          <TextInput value={query} onChangeText={setQuery} placeholder="Filtrer par mot-cle (optionnel)" style={{ borderWidth: 1, borderColor: Theme.colors.surfaceBorder, borderRadius: Theme.radius.sm, padding: 10, backgroundColor: '#FFFFFF' }} />
        </AtomicActionCard>
        <AtomicActionCard title="Collecte Asynchrone" subtitle="Enfile un job Harvester (fallback hors-ligne)" actionName="enqueue-harvest" contextId="example" buttonLabel="Lancer Collecte 202" status={harvestStatus} feedbackText={harvestInfo} onSubmit={triggerHarvest} />
      </View>
    </ScrollView>
  )
}
