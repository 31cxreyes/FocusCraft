package cl.focuscode.focuscraft

import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import androidx.activity.enableEdgeToEdge
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat

class MainActivity : TauriActivity() {
  override fun onCreate(savedInstanceState: Bundle?) {
    enableEdgeToEdge()
    super.onCreate(savedInstanceState)
    pedirRedLocal()
  }

  // Android 17+ exige ACCESS_LOCAL_NETWORK para que la WebView llegue a la PC
  // por Wi-Fi. Va como texto porque compileSdk 36 aun no trae la constante.
  private fun pedirRedLocal() {
    if (Build.VERSION.SDK_INT < 37) return
    val permiso = "android.permission.ACCESS_LOCAL_NETWORK"
    if (ContextCompat.checkSelfPermission(this, permiso) != PackageManager.PERMISSION_GRANTED) {
      ActivityCompat.requestPermissions(this, arrayOf(permiso), 1042)
    }
  }
}
