import { Text, View } from 'react-native'
import { API_BASE_URL } from '@/lib/config'

export default function HomeScreen() {
  return (
    <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24, backgroundColor: '#F4F6F9' }}>
      <View style={{ padding: 24, borderRadius: 20, backgroundColor: '#FFFFFF', maxWidth: 480, width: '100%' }}>
        <Text style={{ fontSize: 24, fontWeight: '700', color: '#1E293B', marginBottom: 8 }}>
          Universal Stack Hybrid Factory
        </Text>
        <Text style={{ fontSize: 16, color: '#475569' }}>
          API cible : {API_BASE_URL}
        </Text>
      </View>
    </View>
  )
}
