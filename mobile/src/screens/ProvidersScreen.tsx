import type { NativeStackScreenProps } from '@react-navigation/native-stack';
import { useState } from 'react';
import {
  ActivityIndicator,
  ScrollView,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';

import type { RootStackParamList } from '../../App';
import { postCoordinate, type RankedProvider } from '../services/api';

type Props = NativeStackScreenProps<RootStackParamList, 'Providers'>;

export default function ProvidersScreen({ route, navigation }: Props) {
  const { result } = route.params;
  const { session_id, intent, candidates_count, ranked, latency_ms } = result;
  const [negotiating, setNegotiating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function negotiate() {
    if (negotiating || ranked.length === 0) return;
    setNegotiating(true);
    setError(null);
    try {
      const co = await postCoordinate(intent, ranked, session_id);
      navigation.navigate('Coordination', { result: co, intent, ranked });
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setNegotiating(false);
    }
  }

  return (
    <ScrollView style={styles.scroll} contentContainerStyle={styles.content}>
      <View style={styles.summary}>
        <Text style={styles.summaryTitle}>
          {ranked.length} of {candidates_count} candidates
        </Text>
        <Text style={styles.summarySub}>
          {intent.service_type.replace('_', ' ')} · {intent.location ?? 'any'} ·{' '}
          {intent.time_hint ?? 'flexible'} · ranked in {latency_ms}ms
        </Text>
      </View>

      {ranked.length === 0 ? (
        <View style={styles.empty}>
          <Text style={styles.emptyText}>
            No providers found for this request. Try a different location or service.
          </Text>
        </View>
      ) : (
        <>
          {ranked.map((r, idx) => (
            <ProviderCard key={r.provider.id} rank={idx + 1} r={r} />
          ))}

          <TouchableOpacity
            style={[styles.negotiateBtn, negotiating && styles.negotiateBtnBusy]}
            onPress={negotiate}
            disabled={negotiating}
          >
            {negotiating ? (
              <View style={styles.negotiateBusy}>
                <ActivityIndicator color="#fff" />
                <Text style={styles.negotiateText}>Messaging providers…</Text>
              </View>
            ) : (
              <Text style={styles.negotiateText}>
                Negotiate with all {ranked.length} →
              </Text>
            )}
          </TouchableOpacity>

          {error && (
            <View style={styles.errorBox}>
              <Text style={styles.errorText}>⚠️ {error}</Text>
            </View>
          )}

          <TouchableOpacity
            style={styles.traceLink}
            onPress={() => navigation.navigate('Trace', { sessionId: session_id })}
          >
            <Text style={styles.traceLinkText}>View reasoning trace →</Text>
          </TouchableOpacity>
        </>
      )}
    </ScrollView>
  );
}

function ProviderCard({ rank, r }: { rank: number; r: RankedProvider }) {
  const p = r.provider;
  const availability = p.availability_today
    ? 'Available today'
    : p.availability_tomorrow
      ? 'Available tomorrow'
      : 'Unavailable';
  return (
    <View style={styles.card}>
      <View style={styles.cardHeader}>
        <View style={styles.rankBadge}>
          <Text style={styles.rankText}>#{rank}</Text>
        </View>
        <View style={styles.cardHeaderText}>
          <Text style={styles.name}>{p.name}</Text>
          <Text style={styles.address}>{p.address_label}</Text>
        </View>
        <View style={styles.scorePill}>
          <Text style={styles.scoreText}>{(r.score * 100).toFixed(0)}</Text>
        </View>
      </View>

      <View style={styles.reasonBox}>
        <Text style={styles.reasonLabel}>Why this pick</Text>
        <Text style={styles.reason}>{r.reason}</Text>
      </View>

      <View style={styles.statsRow}>
        <Stat label="Distance" value={`${r.distance_km.toFixed(1)} km`} />
        <Stat label="Rating" value={`${p.rating} / 5`} />
        <Stat
          label="Price"
          value={`PKR ${formatPkr(p.price_range_pkr[0])}–${formatPkr(p.price_range_pkr[1])}`}
        />
      </View>

      <View style={styles.statsRow}>
        <Stat label="Availability" value={availability} />
        <Stat label="Experience" value={`${p.years_experience}y`} />
        <Stat
          label="Languages"
          value={p.languages_spoken.slice(0, 2).join(', ')}
        />
      </View>
    </View>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <View style={styles.stat}>
      <Text style={styles.statLabel}>{label}</Text>
      <Text style={styles.statValue}>{value}</Text>
    </View>
  );
}

function formatPkr(n: number) {
  if (n >= 1000) return `${(n / 1000).toFixed(n % 1000 === 0 ? 0 : 1)}k`;
  return String(n);
}

const styles = StyleSheet.create({
  scroll: { flex: 1, backgroundColor: '#0f1115' },
  content: { padding: 16, gap: 14 },
  summary: { paddingVertical: 4 },
  summaryTitle: { color: '#fff', fontSize: 16, fontWeight: '700' },
  summarySub: { color: '#9aa0a6', fontSize: 12, marginTop: 4 },
  empty: { padding: 30, alignItems: 'center' },
  emptyText: { color: '#9aa0a6', fontSize: 14, textAlign: 'center' },
  card: {
    backgroundColor: '#1a1f29',
    borderRadius: 16,
    padding: 14,
    gap: 12,
  },
  cardHeader: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  rankBadge: {
    backgroundColor: '#3b82f6',
    borderRadius: 8,
    paddingHorizontal: 8,
    paddingVertical: 4,
  },
  rankText: { color: '#fff', fontWeight: '800', fontSize: 13 },
  cardHeaderText: { flex: 1 },
  name: { color: '#fff', fontWeight: '700', fontSize: 16 },
  address: { color: '#9aa0a6', fontSize: 12, marginTop: 2 },
  scorePill: {
    backgroundColor: '#0f1115',
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: 10,
    minWidth: 42,
    alignItems: 'center',
  },
  scoreText: { color: '#34d399', fontWeight: '800', fontSize: 14 },
  reasonBox: {
    backgroundColor: '#0f1115',
    borderRadius: 12,
    padding: 10,
  },
  reasonLabel: { color: '#9aa0a6', fontSize: 11, marginBottom: 4 },
  reason: { color: '#e5e7eb', fontSize: 13, lineHeight: 18 },
  statsRow: { flexDirection: 'row', justifyContent: 'space-between', gap: 8 },
  stat: { flex: 1 },
  statLabel: { color: '#9aa0a6', fontSize: 10 },
  statValue: { color: '#e5e7eb', fontSize: 12, fontWeight: '600', marginTop: 2 },

  negotiateBtn: {
    backgroundColor: '#3b82f6',
    borderRadius: 14,
    paddingVertical: 14,
    alignItems: 'center',
    marginTop: 4,
  },
  negotiateBtnBusy: { opacity: 0.7 },
  negotiateBusy: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  negotiateText: { color: '#fff', fontWeight: '700', fontSize: 15 },

  errorBox: {
    backgroundColor: '#2a1216',
    borderRadius: 10,
    padding: 12,
    marginTop: 8,
  },
  errorText: { color: '#fca5a5', fontSize: 13 },

  traceLink: {
    paddingVertical: 10,
    alignItems: 'center',
  },
  traceLinkText: { color: '#3b82f6', fontWeight: '600', fontSize: 13 },
});
