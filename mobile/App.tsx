import { NavigationContainer } from '@react-navigation/native';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import { StatusBar } from 'expo-status-bar';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type {
  Booking,
  CoordinateResponse,
  FindProvidersResponse,
  Intent,
  RankedProvider,
} from './src/services/api';
import BookingScreen from './src/screens/BookingScreen';
import ChatScreen from './src/screens/ChatScreen';
import CoordinationScreen from './src/screens/CoordinationScreen';
import ProvidersScreen from './src/screens/ProvidersScreen';
import TraceScreen from './src/screens/TraceScreen';

export type RootStackParamList = {
  Chat: undefined;
  Providers: { result: FindProvidersResponse };
  Coordination: {
    result: CoordinateResponse;
    intent: Intent;
    ranked: RankedProvider[];
  };
  Booking: { booking: Booking | null };
  Trace: { sessionId: string };
};

const Stack = createNativeStackNavigator<RootStackParamList>();

export default function App() {
  return (
    <SafeAreaProvider>
      <StatusBar style="light" />
      <NavigationContainer>
        <Stack.Navigator
          screenOptions={{
            headerStyle: { backgroundColor: '#0f1115' },
            headerTintColor: '#fff',
            contentStyle: { backgroundColor: '#0f1115' },
          }}
        >
          <Stack.Screen
            name="Chat"
            component={ChatScreen}
            options={{ headerShown: false }}
          />
          <Stack.Screen
            name="Providers"
            component={ProvidersScreen}
            options={{ title: 'Top Providers' }}
          />
          <Stack.Screen
            name="Coordination"
            component={CoordinationScreen}
            options={{ title: 'Negotiation' }}
          />
          <Stack.Screen
            name="Booking"
            component={BookingScreen}
            options={{ title: 'Booking Confirmed' }}
          />
          <Stack.Screen
            name="Trace"
            component={TraceScreen}
            options={{ title: 'Reasoning Trace' }}
          />
        </Stack.Navigator>
      </NavigationContainer>
    </SafeAreaProvider>
  );
}
