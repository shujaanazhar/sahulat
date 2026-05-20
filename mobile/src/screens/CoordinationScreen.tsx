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
import { postBook, type ConversationDTO, type TranscriptLine } from '../services/api';

type Props = NativeStackScreenProps<RootStackParamList, 'Coordination'>;

export default function CoordinationScreen({ route, navigation }: Props) {
  const { result, intent, ranked } = route.params;
  const { session_id, transcripts, recommended_provider_id, recommendation_reason, latency_ms } =
    result;
  const winnerName =
    recommended_provider_id
      ? transcripts.find((t) => t.provider_id === recommended_provider_id)?.provider_name
      : null;
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function confirm() {
    if (confirming || !recommended_provider_id) return;
    setConfirming(true);
    setError(null);
    try {
      const res = await postBook({
        intent,
        ranked,
        transcripts,
        recommended_provider_id,
        session_id,
      });
      navigation.navigate('Booking', { booking: res.booking });
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setConfirming(false);
    }
  }

  return (
    <ScrollView style={styles.scroll} contentContainerStyle={styles.content}>
      <View style={styles.summary}>
        <Text style={styles.summaryTitle}>
          {transcripts.length} parallel negotiations · {latency_ms}ms
        </Text>
        <Text style={styles.summarySub}>
          Coordinator Agent messaged each provider in parallel, asking about availability, ETA, and
          price.
        </Text>
      </View>

      {winnerName && (
        <View style={styles.winnerBanner}>
          <Text style={styles.winnerLabel}>RECOMMENDED</Text>
          <Text style={styles.winnerName}>{winnerName}</Text>
          <Text style={styles.winnerReason}>{recommendation_reason}</Text>
        </View>
      )}

      {transcripts.map((t) => (
        <ConversationCard
          key={t.provider_id}
          conv={t}
          isWinner={t.provider_id === recommended_provider_id}
        />
      ))}

      {!winnerName && (
        <View style={styles.noWinner}>
          <Text style={styles.noWinnerText}>No provider committed. Reason: {recommendation_reason}</Text>
        </View>
      )}

      {winnerName && (
        <TouchableOpacity
          style={[styles.confirmBtn, confirming && styles.confirmBtnBusy]}
          onPress={confirm}
          disabled={confirming}
        >
          {confirming ? (
            <View style={styles.confirmBusy}>
              <ActivityIndicator color="#fff" />
              <Text style={styles.confirmText}>Booking…</Text>
            </View>
          ) : (
            <Text style={styles.confirmText}>Confirm booking with {winnerName} →</Text>
          )}
        </TouchableOpacity>
      )}

      {error && (
        <View style={styles.errorBox}>
          <Text style={styles.errorText}>⚠️ {error}</Text>
        </View>
      )}

      <TouchableOpacity
        style={styles.traceBtn}
        onPress={() => navigation.navigate('Trace', { sessionId: session_id })}
      >
        <Text style={styles.traceText}>View reasoning trace →</Text>
      </TouchableOpacity>
    </ScrollView>
  );
}

function ConversationCard({ conv, isWinner }: { conv: ConversationDTO; isWinner: boolean }) {
  const o = conv.offer;
  return (
    <View style={[styles.card, isWinner && styles.cardWinner]}>
      <View style={styles.cardHeader}>
        <Text style={styles.providerName}>{conv.provider_name}</Text>
        {isWinner && <Text style={styles.winnerPill}>✓ chosen</Text>}
      </View>

      <View style={styles.thread}>
        {conv.transcript.map((line, idx) => (
          <Bubble key={idx} line={line} providerName={conv.provider_name} />
        ))}
      </View>

      <View style={styles.offerBox}>
        <Text style={styles.offerLabel}>Offer extracted</Text>
        <View style={styles.offerGrid}>
          <Stat
            label="Commits"
            value={o.will_come ? 'Yes' : 'No'}
            color={o.will_come ? '#34d399' : '#f87171'}
          />
          <Stat
            label="ETA"
            value={o.eta_minutes ? `${o.eta_minutes}m` : '—'}
          />
          <Stat
            label="Price"
            value={o.quoted_price_pkr ? `PKR ${formatPkr(o.quoted_price_pkr)}` : '—'}
          />
        </View>
        {o.proposed_time && (
          <Text style={styles.offerTime}>Proposed time: {o.proposed_time}</Text>
        )}
        {o.notes && o.notes.startsWith('[') && (
          <Text style={styles.offerNote}>{o.notes}</Text>
        )}
      </View>
    </View>
  );
}

function Bubble({ line, providerName }: { line: TranscriptLine; providerName: string }) {
  const isCustomer = line.speaker === 'customer';
  return (
    <View style={[styles.bubbleRow, isCustomer ? styles.bubbleRowRight : styles.bubbleRowLeft]}>
      <View style={[styles.bubble, isCustomer ? styles.bubbleCustomer : styles.bubbleProvider]}>
        <Text style={styles.bubbleSpeaker}>
          {isCustomer ? 'Customer Agent' : providerName}
        </Text>
        <Text style={styles.bubbleText}>{line.text}</Text>
      </View>
    </View>
  );
}

function Stat({ label, value, color }: { label: string; value: string; color?: string }) {
  return (
    <View style={styles.stat}>
      <Text style={styles.statLabel}>{label}</Text>
      <Text style={[styles.statValue, color ? { color } : null]}>{value}</Text>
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
  summarySub: { color: '#9aa0a6', fontSize: 12, marginTop: 4, lineHeight: 16 },

  winnerBanner: {
    backgroundColor: '#1e3a2a',
    borderRadius: 14,
    padding: 14,
    borderWidth: 1,
    borderColor: '#34d399',
  },
  winnerLabel: { color: '#34d399', fontSize: 10, fontWeight: '800', letterSpacing: 1 },
  winnerName: { color: '#fff', fontSize: 18, fontWeight: '700', marginTop: 4 },
  winnerReason: { color: '#c1e8d4', fontSize: 13, marginTop: 4 },

  card: {
    backgroundColor: '#1a1f29',
    borderRadius: 16,
    padding: 14,
    gap: 12,
  },
  cardWinner: { borderWidth: 1, borderColor: '#34d399' },
  cardHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  providerName: { color: '#fff', fontWeight: '700', fontSize: 15 },
  winnerPill: {
    color: '#34d399',
    fontSize: 11,
    fontWeight: '700',
    backgroundColor: '#0f1115',
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 8,
  },

  thread: { gap: 6 },
  bubbleRow: { flexDirection: 'row' },
  bubbleRowLeft: { justifyContent: 'flex-start' },
  bubbleRowRight: { justifyContent: 'flex-end' },
  bubble: {
    maxWidth: '85%',
    borderRadius: 12,
    paddingHorizontal: 10,
    paddingVertical: 7,
  },
  bubbleCustomer: { backgroundColor: '#0f1115' },
  bubbleProvider: { backgroundColor: '#243043' },
  bubbleSpeaker: { color: '#9aa0a6', fontSize: 9, marginBottom: 2 },
  bubbleText: { color: '#e5e7eb', fontSize: 13, lineHeight: 17 },

  offerBox: {
    backgroundColor: '#0f1115',
    borderRadius: 10,
    padding: 10,
  },
  offerLabel: { color: '#9aa0a6', fontSize: 10, marginBottom: 6, letterSpacing: 0.5 },
  offerGrid: { flexDirection: 'row', justifyContent: 'space-between', gap: 8 },
  stat: { flex: 1 },
  statLabel: { color: '#9aa0a6', fontSize: 10 },
  statValue: { color: '#e5e7eb', fontSize: 13, fontWeight: '700', marginTop: 2 },
  offerTime: { color: '#cdd6e0', fontSize: 12, marginTop: 6 },
  offerNote: { color: '#fbbf24', fontSize: 10, marginTop: 4, fontStyle: 'italic' },

  noWinner: { padding: 16, alignItems: 'center' },
  noWinnerText: { color: '#9aa0a6', fontSize: 13, textAlign: 'center' },

  confirmBtn: {
    backgroundColor: '#34d399',
    borderRadius: 14,
    paddingVertical: 14,
    alignItems: 'center',
  },
  confirmBtnBusy: { opacity: 0.7 },
  confirmBusy: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  confirmText: { color: '#0f1115', fontWeight: '800', fontSize: 15 },

  traceBtn: {
    backgroundColor: '#1a1f29',
    borderRadius: 14,
    paddingVertical: 12,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: '#3b82f6',
  },
  traceText: { color: '#3b82f6', fontWeight: '700', fontSize: 13 },

  errorBox: {
    backgroundColor: '#2a1216',
    borderRadius: 10,
    padding: 12,
  },
  errorText: { color: '#fca5a5', fontSize: 13 },
});
