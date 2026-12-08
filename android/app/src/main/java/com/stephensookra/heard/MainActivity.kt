package com.stephensookra.heard

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp

class MainActivity : ComponentActivity() {

    private lateinit var safetyScreen: SafetyScreen

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val rulesJson = assets.open("safety_rules.json").readBytes().toString(Charsets.UTF_8)
        safetyScreen = SafetyScreen(rulesJson)
        setContent {
            MaterialTheme {
                Surface(modifier = Modifier.fillMaxSize()) {
                    HeardScreen(safetyScreen)
                }
            }
        }
    }
}

@Composable
private fun HeardScreen(safetyScreen: SafetyScreen) {
    val context = LocalContext.current
    var question by rememberSaveable { mutableStateOf("") }
    var label by remember { mutableStateOf("") }
    var card by remember { mutableStateOf<SafetyCard?>(null) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp)
    ) {
        OutlinedTextField(
            value = question,
            onValueChange = { question = it },
            label = { Text("Your question") },
            modifier = Modifier.fillMaxWidth()
        )

        Spacer(modifier = Modifier.height(8.dp))

        Button(
            onClick = {
                label = safetyScreen.label(question)
                card = safetyScreen.card(label)
            },
            modifier = Modifier.fillMaxWidth()
        ) {
            Text("Ask")
        }

        Spacer(modifier = Modifier.height(16.dp))

        if (label.isNotEmpty()) {
            val currentCard = card
            if (currentCard != null) {
                for (line in currentCard.lines) {
                    when {
                        line.contains("Call: 988") -> TextButton(onClick = {
                            context.startActivity(
                                Intent(Intent.ACTION_DIAL, Uri.parse("tel:988"))
                            )
                        }) {
                            Text(line, style = MaterialTheme.typography.headlineSmall)
                        }
                        line.contains("Text: 988") -> TextButton(onClick = {
                            context.startActivity(
                                Intent(Intent.ACTION_SENDTO, Uri.parse("smsto:988"))
                            )
                        }) {
                            Text(line, style = MaterialTheme.typography.headlineSmall)
                        }
                        line == "Chat" -> TextButton(onClick = {
                            context.startActivity(
                                Intent(
                                    Intent.ACTION_VIEW,
                                    Uri.parse("https://988lifeline.org/chat/")
                                )
                            )
                        }) {
                            Text(line, style = MaterialTheme.typography.headlineSmall)
                        }
                        line.contains("911") -> TextButton(onClick = {
                            context.startActivity(
                                Intent(Intent.ACTION_DIAL, Uri.parse("tel:911"))
                            )
                        }) {
                            Text(line, style = MaterialTheme.typography.headlineSmall)
                        }
                        else -> Text(
                            text = line,
                            style = MaterialTheme.typography.headlineSmall
                        )
                    }
                    Spacer(modifier = Modifier.height(4.dp))
                }
            } else {
                Text(
                    text = "Online answers come in the next step.",
                    style = MaterialTheme.typography.bodyLarge
                )
            }
        }

        Spacer(modifier = Modifier.weight(1f))

        Text(
            text = "Not affiliated with or endorsed by FDA.",
            style = MaterialTheme.typography.bodySmall
        )
    }
}
