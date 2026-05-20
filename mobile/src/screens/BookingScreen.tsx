import type { NativeStackScreenProps } from '@react-navigation/native-stack';
import { ScrollView, StyleSheet, Text, TouchableOpacity, View } from 'react-native';

import type { RootStackParamList } from '../../App';
import type { FollowUpKind } from '../services/api';

type Props = NativeStackScreenProps<RootStackParamList, 'Booking'>;

function kindColor(kind: FollowUpKind): string {
  switch (kind) {
    case 'reminder':
      return '#3b82f6';
    case 'status_check':
      return '#f59e0b';
    case 'review_request':
      return '#a78bfa';
  }
}

export default function BookingScreen({ route, navigation }: Props) {
  const { booking } = route.params;

  if (!booking) {
    return (
      <View style={styles.empty}>
        <Text style={styles.emptyText}>No booking record.</Text>
      </View>
    );
  }

  return (
    <ScrollView style={styles.scroll} contentContainerStyle={styles.content}>
      <View style={styles.badge}>
        <Text style={styles.badgeText}>● {booking.status.toUpperCase()}</Text>
      </View>

      <View style={styles.card}>
        <Text style={styles.label}>Provider</Text>
        <Text style={styles.value}>{booking.provider_name}</Text>

        <View style={styles.divider} />

        <Text style={styles.label}>Service</Text>
        <Text style={styles.value}>
          {booking.service_type.replace('_', ' ')} · {booking.location ?? 'your location'}
        </Text>

        <View style={styles.divider} />

        <Text style={styles.label}>Scheduled</Text>
        <Text style={styles.value}>{booking.scheduled_at_label}</Text>

        <View style={styles.divider} />

        <View style={styles.row}>
          <View style={styles.col}>
            <Text style={styles.label}>Price</Text>
            <Text style={styles.value}>
              {booking.quoted_price_pkr ? `PKR ${booking.quoted_price_pkr}` : '—'}
            </Text>
          </View>
          <View style={styles.col}>
            <Text style={styles.label}>ETA</Text>
            <Text style={styles.value}>
              {booking.eta_minutes ? `${booking.eta_minutes} min` : '—'}
            </Text>
          </View>
        </View>
      </View>

      <View style={styles.msgCard}>
        <Text style={styles.msgLabel}>Confirmation sent</Text>
        <Text style={styles.msgText}>{booking.confirmation_message}</Text>
      </View>

      <View style={styles.reminderCard}>
        <Text style={styles.reminderLabel}>📅 Reminder scheduled</Text>
        <Text style={styles.reminderText}>{booking.reminder_at_label}</Text>
      </View>

      {booking.followups.length > 0 && (
        <View style={styles.followupCard}>
          <Text style={styles.followupTitle}>Follow-up schedule</Text>
          <Text style={styles.followupSub}>
            From the Follow-up Agent · {booking.followups.length} events
          </Text>
          {booking.followups.map((f) => (
            <View key={f.seq} style={styles.followupRow}>
              <View style={[styles.followupDot, { backgroundColor: kindColor(f.kind) }]} />
              <View style={styles.followupBody}>
                <View style={styles.followupHeader}>
                  <Text style={[styles.followupKind, { color: kindColor(f.kind) }]}>
                    {f.kind.replace('_', ' ')}
                  </Text>
                  <Text style={styles.followupWhen}>{f.when_label}</Text>
                </View>
                <Text style={styles.followupMsg}>{f.message}</Text>
              </View>
            </View>
          ))}
        </View>
      )}

      <View style={styles.metaCard}>
        <Text style={styles.metaLabel}>booking_id</Text>
        <Text style={styles.metaValue}>{booking.booking_id}</Text>
        <Text style={[styles.metaLabel, { marginTop: 8 }]}>created_at</Text>
        <Text style={styles.metaValue}>{booking.created_at}</Text>
      </View>

      <TouchableOpacity
        style={styles.traceBtn}
        onPress={() =>
          navigation.navigate('Trace', { sessionId: booking.session_id })
        }
      >
        <Text style={styles.traceText}>View reasoning trace →</Text>
      </TouchableOpacity>

      <TouchableOpacity
        style={styles.homeBtn}
        onPress={() => navigation.popToTop()}
      >
        <Text style={styles.homeText}>Back to chat</Text>
      </TouchableOpacity>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  scroll: { flex: 1, backgroundColor: '#0f1115' },
  content: { padding: 16, gap: 14 },
  empty: { flex: 1, justifyContent: 'center', alignItems: 'center', backgroundColor: '#0f1115' },
  emptyText: { color: '#9aa0a6' },

  badge: {
    alignSelf: 'flex-start',
    backgroundColor: '#1e3a2a',
    borderRadius: 999,
    paddingHorizontal: 12,
    paddingVertical: 5,
    borderWidth: 1,
    borderColor: '#34d399',
  },
  badgeText: { color: '#34d399', fontWeight: '800', fontSize: 11, letterSpacing: 1 },

  card: {
    backgroundColor: '#1a1f29',
    borderRadius: 16,
    padding: 16,
  },
  label: { color: '#9aa0a6', fontSize: 11, marginBottom: 4, letterSpacing: 0.5 },
  value: { color: '#fff', fontSize: 16, fontWeight: '600' },
  divider: { height: 1, backgroundColor: '#0f1115', marginVertical: 12 },
  row: { flexDirection: 'row', gap: 12 },
  col: { flex: 1 },

  msgCard: {
    backgroundColor: '#243043',
    borderRadius: 14,
    padding: 14,
  },
  msgLabel: { color: '#9aa0a6', fontSize: 10, letterSpacing: 0.5, marginBottom: 6 },
  msgText: { color: '#e5e7eb', fontSize: 14, lineHeight: 20 },

  reminderCard: {
    backgroundColor: '#1a1f29',
    borderRadius: 14,
    padding: 14,
    borderWidth: 1,
    borderColor: '#3b82f6',
  },
  reminderLabel: { color: '#3b82f6', fontWeight: '700', fontSize: 13 },
  reminderText: { color: '#cdd6e0', fontSize: 13, marginTop: 4 },

  metaCard: {
    backgroundColor: '#0f1115',
    borderRadius: 10,
    padding: 12,
    borderWidth: 1,
    borderColor: '#1f232b',
  },
  metaLabel: { color: '#9aa0a6', fontSize: 9, letterSpacing: 0.5 },
  metaValue: { color: '#9aa0a6', fontSize: 11, marginTop: 2, fontFamily: 'monospace' },

  traceBtn: {
    backgroundColor: '#1a1f29',
    borderRadius: 14,
    paddingVertical: 14,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: '#3b82f6',
  },
  traceText: { color: '#3b82f6', fontWeight: '700', fontSize: 14 },

  homeBtn: {
    backgroundColor: '#1a1f29',
    borderRadius: 14,
    paddingVertical: 14,
    alignItems: 'center',
  },
  homeText: { color: '#9aa0a6', fontSize: 14 },

  followupCard: {
    backgroundColor: '#1a1f29',
    borderRadius: 14,
    padding: 14,
    gap: 12,
  },
  followupTitle: { color: '#fff', fontSize: 14, fontWeight: '700' },
  followupSub: { color: '#9aa0a6', fontSize: 11, marginTop: -8, marginBottom: 4 },
  followupRow: { flexDirection: 'row', gap: 10, alignItems: 'flex-start' },
  followupDot: {
    width: 10,
    height: 10,
    borderRadius: 5,
    marginTop: 6,
  },
  followupBody: { flex: 1 },
  followupHeader: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  followupKind: { fontSize: 10, fontWeight: '800', letterSpacing: 0.5, textTransform: 'uppercase' },
  followupWhen: { color: '#9aa0a6', fontSize: 10 },
  followupMsg: { color: '#cdd6e0', fontSize: 12, marginTop: 4, lineHeight: 17 },
});
