package com.example.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.material3.TextField
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import com.google.firebase.Firebase
import com.google.firebase.analytics.analytics

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val preferences = getSharedPreferences("notes", MODE_PRIVATE)
        setContent {
            var note by remember { mutableStateOf(preferences.getString("note", "").orEmpty()) }
            Column {
                TextField(value = note, onValueChange = { note = it })
                Button(
                    onClick = {
                        preferences.edit().putString("note", note).apply()
                        Firebase.analytics.logEvent("note_saved", null)
                    },
                ) {
                    Text("Save")
                }
            }
        }
    }
}
