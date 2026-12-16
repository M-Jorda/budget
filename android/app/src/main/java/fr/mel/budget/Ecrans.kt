package fr.mel.budget

import android.content.SharedPreferences
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.text.NumberFormat
import java.text.SimpleDateFormat
import java.util.Date
import java.time.LocalDate
import java.time.YearMonth
import java.time.format.DateTimeFormatter
import java.util.Locale
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

private fun euros(centimes: Long): String =
    NumberFormat.getCurrencyInstance(Locale.FRANCE).format(centimes / 100.0)

@Composable
private fun Page(contenu: @Composable ColumnScope.() -> Unit) {
    Surface(Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
        Column(
            Modifier.safeDrawingPadding().verticalScroll(rememberScrollState()).padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
            content = contenu,
        )
    }
}

@Composable
private fun Carte(contenu: @Composable ColumnScope.() -> Unit) {
    Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)) {
        Column(Modifier.fillMaxWidth().padding(16.dp), Arrangement.spacedBy(10.dp), content = contenu)
    }
}

@Composable
fun EcranVerrouille(ouvrir: () -> Unit) = Page {
    Text("Budget est verrouillé", fontSize = 24.sp, fontWeight = FontWeight.Bold)
    Button(onClick = ouvrir, Modifier.fillMaxWidth().heightIn(min = 52.dp)) { Text("Déverrouiller") }
}

@Composable
fun Application(reglages: SharedPreferences, etat: EtatApp, choisirPdf: () -> Unit) {
    var adresse by remember { mutableStateOf(reglages.getString("adresse", "").orEmpty()) }
    var jeton by remember { mutableStateOf(reglages.getString("jeton", "").orEmpty()) }
    var modifier by remember { mutableStateOf(adresse.isEmpty() || jeton.isEmpty()) }

    if (modifier) {
        EcranReglages(adresse, jeton) { a, j ->
            if (a != adresse || j != jeton) Cache.vider()
            reglages.edit().putString("adresse", a).putString("jeton", j).apply()
            adresse = a
            jeton = j
            modifier = false
        }
        return
    }

    // Cet écran n'existe que déverrouillé : rien ne part avant.
    val fichiers = LocalContext.current.applicationContext.contentResolver
    LaunchedEffect(etat.attente, etat.aConfirmer, etat.envoiEnCours) {
        etat.envoyer(fichiers, adresse, jeton)
    }

    LaunchedEffect(adresse, jeton) {
        withContext(Dispatchers.IO) { runCatching { synchroniser(adresse, jeton) } }
    }

    val couleurs = MaterialTheme.colorScheme
    Scaffold(
        containerColor = couleurs.background,
        topBar = {
            Cache.horsLigne?.let { date ->
                Surface(color = couleurs.surfaceVariant) {
                    Text(
                        "Hors ligne · données du ${SimpleDateFormat("d MMMM 'à' HH:mm", Locale.FRANCE).format(Date(date))}",
                        Modifier.fillMaxWidth().statusBarsPadding().padding(12.dp),
                        color = couleurs.onSurface,
                    )
                }
            }
        },
        bottomBar = {
            NavigationBar(containerColor = couleurs.surface) {
                Onglet.entries.forEach {
                    NavigationBarItem(
                        selected = etat.onglet == it,
                        onClick = { etat.onglet = it },
                        icon = { Icon(painterResource(it.icone), contentDescription = null) },
                        label = { Text(it.titre) },
                        colors = NavigationBarItemDefaults.colors(
                            selectedIconColor = couleurs.onPrimary,
                            selectedTextColor = couleurs.onSurface,
                            indicatorColor = couleurs.primary,
                            unselectedIconColor = couleurs.onSurfaceVariant,
                            unselectedTextColor = couleurs.onSurfaceVariant,
                        ),
                    )
                }
            }
        },
    ) { marges ->
        Box(Modifier.padding(marges).consumeWindowInsets(marges)) {
            when (etat.onglet) {
                Onglet.ACCUEIL -> EcranAccueil(adresse, jeton, etat) { modifier = true }
                Onglet.OPERATIONS -> EcranOperations(adresse, jeton, etat)
                Onglet.ECONOMIES -> EcranEconomies(adresse, jeton, etat)
                Onglet.AJOUTER -> EcranAjouter(etat, choisirPdf)
            }
        }
    }
}

/** Charge hors du fil d'affichage ; null tant que la réponse n'est pas là. */
@Composable
private fun <T> charger(essai: Int, mois: String? = null, appel: () -> T): Result<T>? {
    var resultat by remember { mutableStateOf<Result<T>?>(null) }
    LaunchedEffect(essai, mois) {
        resultat = null
        resultat = withContext(Dispatchers.IO) { runCatching(appel) }
    }
    return resultat
}

@Composable
private fun Erreur(e: Throwable) {
    Carte { Text("Impossible de joindre le serveur : ${e.message}", color = MaterialTheme.colorScheme.error) }
}

@Composable
private fun EcranReglages(adresse: String, jeton: String, enregistrer: (String, String) -> Unit) {
    var a by remember { mutableStateOf(adresse.ifEmpty { "https://" }) }
    var j by remember { mutableStateOf(jeton) }
    Page {
        Text("Connexion au serveur", fontSize = 24.sp, fontWeight = FontWeight.Bold)
        OutlinedTextField(a, { a = it }, Modifier.fillMaxWidth(), label = { Text("Adresse") }, singleLine = true)
        OutlinedTextField(
            j, { j = it }, Modifier.fillMaxWidth(), label = { Text("Jeton") }, singleLine = true,
            visualTransformation = PasswordVisualTransformation(),
        )
        Button(onClick = { enregistrer(a.trim(), j.trim()) }, Modifier.fillMaxWidth().heightIn(min = 52.dp)) {
            Text("Enregistrer")
        }
    }
}

@Composable
private fun EcranAccueil(adresse: String, jeton: String, etat: EtatApp, reglages: () -> Unit) {
    var essai by remember { mutableIntStateOf(0) }
    val r = charger(essai, etat.mois) { chargerResume(adresse, jeton, etat.mois) }
    Page {
        ChoixMois(adresse, jeton, etat, essai)
        if (r == null) {
            CircularProgressIndicator(Modifier.align(Alignment.CenterHorizontally))
        } else {
            r.onSuccess { Accueil(it) }.onFailure { Erreur(it) }
            OutlinedButton(onClick = { essai++ }, Modifier.fillMaxWidth()) { Text("Actualiser") }
            TextButton(onClick = reglages) { Text("Réglages") }
        }
    }
}

@Composable
private fun ChoixMois(adresse: String, jeton: String, etat: EtatApp, essai: Int) {
    // En cas d'erreur, l'écran affiche déjà le message : ici on ne montre rien.
    val liste = charger(essai) { chargerMois(adresse, jeton) }?.getOrNull()
    if (liste.isNullOrEmpty()) return
    val position = liste.indexOf(etat.mois).let { if (it < 0) liste.lastIndex else it }
    Row(Modifier.fillMaxWidth(), Arrangement.SpaceBetween, Alignment.CenterVertically) {
        TextButton(onClick = { etat.mois = liste[position - 1] }, enabled = position > 0) {
            Text("◀", fontSize = 22.sp, modifier = Modifier.semantics { contentDescription = "Mois précédent" })
        }
        Text(nomDuMois(liste[position]), fontSize = 20.sp, fontWeight = FontWeight.Bold)
        TextButton(onClick = { etat.mois = liste[position + 1] }, enabled = position < liste.lastIndex) {
            Text("▶", fontSize = 22.sp, modifier = Modifier.semantics { contentDescription = "Mois suivant" })
        }
    }
}

private fun nomDuMois(mois: String): String =
    majuscule(YearMonth.parse(mois).format(DateTimeFormatter.ofPattern("LLLL yyyy", Locale.FRANCE)))

@Composable
private fun Accueil(r: Resume) {
    val couleurs = MaterialTheme.colorScheme
    Text("Relevé à jour au ${r.aJourAu}", color = couleurs.onSurfaceVariant)
    Carte {
        Text(if (r.parJour != null) "Il vous reste à dépenser" else "Marge du mois", color = couleurs.onSurfaceVariant)
        Text(
            euros(r.reste), fontSize = 44.sp, fontWeight = FontWeight.Bold,
            color = if (r.reste < 0) couleurs.error else couleurs.primary,
        )
        Text("sur ${euros(r.revenu)}" + (r.parJour?.let { " · soit ${euros(it)} par jour" } ?: ""))
        LinearProgressIndicator(
            progress = { if (r.revenu > 0) (r.depense.toFloat() / r.revenu).coerceIn(0f, 1f) else 1f },
            Modifier.fillMaxWidth(),
        )
    }
    val (depassees, autres) = r.categories.partition { it.depassement > 0 }
    if (depassees.isNotEmpty()) Carte {
        Text("Plafonds dépassés : ${depassees.size}", color = couleurs.error, fontWeight = FontWeight.Bold)
        depassees.forEach { Jauge(it) }
    }
    Carte { autres.forEach { Jauge(it) } }
}

@Composable
private fun Jauge(c: Categorie) {
    val couleurs = MaterialTheme.colorScheme
    val couleur = if (c.depassement > 0) couleurs.error else couleurs.primary
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text("${c.nom.replaceFirstChar { it.uppercase() }} : ${euros(c.depense)} / ${euros(c.plafond)}")
        LinearProgressIndicator(
            progress = { if (c.plafond > 0) (c.depense.toFloat() / c.plafond).coerceIn(0f, 1f) else 1f },
            Modifier.fillMaxWidth(), color = couleur,
        )
        Text(
            if (c.depassement > 0) "${euros(c.depassement)} en trop" else "reste ${euros(c.plafond - c.depense)}",
            fontSize = 12.sp, color = if (c.depassement > 0) couleurs.error else couleurs.onSurfaceVariant,
        )
    }
}

private fun majuscule(texte: String) = texte.replaceFirstChar { it.uppercase() }

private fun libelle(categorie: String) = if (categorie == "autres") "Non reconnu" else majuscule(categorie)

private fun jour(date: String): String = runCatching {
    majuscule(LocalDate.parse(date).format(DateTimeFormatter.ofPattern("EEEE d MMMM yyyy", Locale.FRANCE)))
}.getOrDefault(date)

@Composable
private fun EcranOperations(adresse: String, jeton: String, etat: EtatApp) {
    var essai by remember { mutableIntStateOf(0) }
    var filtre by remember { mutableStateOf<String?>(null) }
    var choisie by remember { mutableStateOf<Operation?>(null) }
    val r = charger(essai, etat.mois) { chargerOperations(adresse, jeton, etat.mois) }
    val couleurs = MaterialTheme.colorScheme

    Surface(Modifier.fillMaxSize(), color = couleurs.background) {
        LazyColumn(
            Modifier.safeDrawingPadding(),
            contentPadding = PaddingValues(20.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            item { Text("Opérations", fontSize = 24.sp, fontWeight = FontWeight.Bold) }
            item { ChoixMois(adresse, jeton, etat, essai) }
            if (r == null) {
                item { Box(Modifier.fillMaxWidth(), Alignment.Center) { CircularProgressIndicator() } }
                return@LazyColumn
            }
            r.onSuccess { toutes ->
                val categories = (toutes.map { it.categorie } + listOfNotNull(filtre)).distinct().sorted()
                item {
                    LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        items(listOf<String?>(null) + categories) { c ->
                            FilterChip(
                                selected = filtre == c,
                                onClick = { filtre = c },
                                label = { Text(c?.let(::libelle) ?: "Toutes") },
                                colors = FilterChipDefaults.filterChipColors(
                                    selectedContainerColor = couleurs.primary,
                                    selectedLabelColor = couleurs.onPrimary,
                                ),
                            )
                        }
                    }
                }
                val visibles = toutes.filter { filtre == null || it.categorie == filtre }
                if (visibles.isEmpty()) item { Text("Aucune opération.", color = couleurs.onSurfaceVariant) }
                visibles.groupBy { it.date }.forEach { (date, operations) ->
                    item { Text(jour(date), color = couleurs.onSurfaceVariant, fontWeight = FontWeight.Bold) }
                    items(operations) { LigneOperation(it) { choisie = it } }
                }
            }.onFailure { item { Erreur(it) } }
            item { OutlinedButton(onClick = { essai++ }, Modifier.fillMaxWidth()) { Text("Actualiser") } }
        }
    }

    choisie?.let { operation ->
        ChoixCategorie(adresse, jeton, operation, fermer = { choisie = null }) {
            choisie = null
            essai++
        }
    }
}

@Composable
private fun LigneOperation(o: Operation, toucher: () -> Unit) {
    val couleurs = MaterialTheme.colorScheme
    val inconnue = o.categorie == "autres"
    Card(
        onClick = toucher,
        colors = CardDefaults.cardColors(containerColor = couleurs.surface),
        border = if (inconnue) BorderStroke(2.dp, couleurs.primary) else null,
    ) {
        Row(Modifier.fillMaxWidth().padding(14.dp), Arrangement.spacedBy(12.dp), Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(o.commercant)
                Text(
                    libelle(o.categorie), fontSize = 12.sp,
                    color = if (inconnue) couleurs.primary else couleurs.onSurfaceVariant,
                    fontWeight = if (inconnue) FontWeight.Bold else null,
                )
            }
            Text(euros(o.centimes), fontWeight = FontWeight.Bold)
        }
    }
}

@Composable
private fun ChoixCategorie(
    adresse: String,
    jeton: String,
    operation: Operation,
    fermer: () -> Unit,
    corrigee: () -> Unit,
) {
    val categories = charger(0) { chargerCategories(adresse, jeton) }
    val portee = rememberCoroutineScope()
    var envoi by remember { mutableStateOf(false) }
    var erreur by remember { mutableStateOf<String?>(null) }
    val couleurs = MaterialTheme.colorScheme

    AlertDialog(
        onDismissRequest = fermer,
        containerColor = couleurs.surface,
        title = { Text(operation.commercant) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState())) {
                erreur?.let { Text(it, color = couleurs.error) }
                if (categories == null || envoi) CircularProgressIndicator()
                categories?.onSuccess { liste ->
                    liste.forEach { c ->
                        TextButton(
                            enabled = !envoi,
                            modifier = Modifier.fillMaxWidth(),
                            onClick = {
                                envoi = true
                                erreur = null
                                portee.launch {
                                    withContext(Dispatchers.IO) {
                                        runCatching { corriger(adresse, jeton, operation.commercant, c) }
                                    }.onSuccess { corrigee() }.onFailure { erreur = it.message }
                                    envoi = false
                                }
                            },
                        ) { Text(libelle(c)) }
                    }
                }?.onFailure { Text("Impossible de charger les catégories : ${it.message}", color = couleurs.error) }
            }
        },
        confirmButton = { TextButton(onClick = fermer) { Text("Annuler") } },
    )
}

@Composable
private fun EcranEconomies(adresse: String, jeton: String, etat: EtatApp) {
    var essai by remember { mutableIntStateOf(0) }
    val r = charger(essai, etat.mois) { chargerEconomies(adresse, jeton, etat.mois) }
    Page {
        ChoixMois(adresse, jeton, etat, essai)
        if (r == null) {
            CircularProgressIndicator(Modifier.align(Alignment.CenterHorizontally))
        } else {
            r.onSuccess { Contenu(it) }.onFailure { Erreur(it) }
            OutlinedButton(onClick = { essai++ }, Modifier.fillMaxWidth()) { Text("Actualiser") }
        }
    }
}

@Composable
private fun Contenu(e: Economies) {
    val couleurs = MaterialTheme.colorScheme
    Text(
        "Abonnements : ${euros(e.abonnements.sumOf { it.montant })} par mois",
        fontSize = 24.sp, fontWeight = FontWeight.Bold,
    )
    Carte {
        if (e.abonnements.isEmpty()) Text("Aucun abonnement détecté.")
        e.abonnements.forEach { a ->
            Column {
                Text("${a.nom} : ${euros(a.montant)}")
                if (a.hausse > 0) Text("En hausse de ${euros(a.hausse)}", color = couleurs.error)
            }
        }
    }
    Carte {
        Text("Pistes d'économies", fontWeight = FontWeight.Bold)
        if (e.pistes.isEmpty()) Text("Aucune piste sur ce mois.")
        e.pistes.forEach { Text("${it.nom} : ${euros(it.total)} en ${it.nombre} fois") }
    }
    Carte { Text("Frais bancaires du mois, hors cotisation : ${euros(e.frais)}") }
}

@Composable
private fun EcranAjouter(etat: EtatApp, choisirPdf: () -> Unit) {
    val couleurs = MaterialTheme.colorScheme
    Page {
        Text("Ajouter un relevé", fontSize = 24.sp, fontWeight = FontWeight.Bold)
        Text("Fichier PDF de 5 Mo au plus.", color = couleurs.onSurfaceVariant)
        Button(
            onClick = choisirPdf,
            Modifier.fillMaxWidth().heightIn(min = 52.dp),
            enabled = !etat.envoiEnCours,
        ) { Text("Choisir un fichier PDF") }
        if (etat.envoiEnCours) {
            CircularProgressIndicator(Modifier.align(Alignment.CenterHorizontally))
            Text("Envoi en cours…")
        }
        etat.message?.let { m ->
            Carte {
                m.onSuccess { Text(it) }
                    .onFailure { Text("Envoi impossible : ${it.message}", color = couleurs.error) }
            }
        }
    }
    if (etat.attente != null && etat.aConfirmer) AlertDialog(
        onDismissRequest = etat::annuler,
        containerColor = couleurs.surface,
        title = { Text("Envoyer ce relevé ?") },
        text = { Text("Le PDF reçu par partage sera envoyé à votre serveur.") },
        confirmButton = { TextButton(onClick = etat::confirmer) { Text("Envoyer") } },
        dismissButton = { TextButton(onClick = etat::annuler) { Text("Annuler") } },
    )
}
