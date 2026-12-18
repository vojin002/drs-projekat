-- Struktura baze "ribolov" (MySQL 8.4), izvezena iz baze napravljene Alembic migracijama.
-- Sluzi za pregled. Baza se pravi komandom: flask db upgrade

-- MySQL dump 10.13  Distrib 8.4.13, for Linux (x86_64)
--
-- Host: localhost    Database: ribolov
-- ------------------------------------------------------
-- Server version	8.4.13

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Table structure for table `dnevnik_ulova`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `dnevnik_ulova` (
  `id` int NOT NULL AUTO_INCREMENT,
  `tezina` decimal(5,2) NOT NULL,
  `duzina` decimal(5,2) NOT NULL,
  `datum_ulova` datetime NOT NULL,
  `slika_ulova_url` varchar(500) DEFAULT NULL,
  `id_ribe` int NOT NULL,
  `id_korisnika` int NOT NULL,
  `id_lokacije` int NOT NULL,
  PRIMARY KEY (`id`),
  KEY `id_korisnika` (`id_korisnika`),
  KEY `id_lokacije` (`id_lokacije`),
  KEY `id_ribe` (`id_ribe`),
  CONSTRAINT `dnevnik_ulova_ibfk_1` FOREIGN KEY (`id_korisnika`) REFERENCES `korisnik` (`id`) ON DELETE CASCADE,
  CONSTRAINT `dnevnik_ulova_ibfk_2` FOREIGN KEY (`id_lokacije`) REFERENCES `lokacija` (`id`) ON DELETE CASCADE,
  CONSTRAINT `dnevnik_ulova_ibfk_3` FOREIGN KEY (`id_ribe`) REFERENCES `riba` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `ck_dnevnik_ulova_duzina` CHECK ((`duzina` > 0)),
  CONSTRAINT `ck_dnevnik_ulova_tezina` CHECK ((`tezina` > 0))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `dodatno_oznacava`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `dodatno_oznacava` (
  `id` int NOT NULL AUTO_INCREMENT,
  `id_lokacije` int NOT NULL,
  `id_oznake` int NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_dodatno_oznacava_lokacija_oznaka` (`id_lokacije`,`id_oznake`),
  KEY `id_oznake` (`id_oznake`),
  CONSTRAINT `dodatno_oznacava_ibfk_1` FOREIGN KEY (`id_lokacije`) REFERENCES `lokacija` (`id`) ON DELETE CASCADE,
  CONSTRAINT `dodatno_oznacava_ibfk_2` FOREIGN KEY (`id_oznake`) REFERENCES `oznaka` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `komentar`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `komentar` (
  `id` int NOT NULL AUTO_INCREMENT,
  `naslov` varchar(100) NOT NULL,
  `tekst` text NOT NULL,
  `slika_ulova_url` varchar(500) DEFAULT NULL,
  `datum` datetime NOT NULL DEFAULT (now()),
  `id_korisnika` int NOT NULL,
  `id_lokacije` int NOT NULL,
  PRIMARY KEY (`id`),
  KEY `id_korisnika` (`id_korisnika`),
  KEY `id_lokacije` (`id_lokacije`),
  CONSTRAINT `komentar_ibfk_1` FOREIGN KEY (`id_korisnika`) REFERENCES `korisnik` (`id`) ON DELETE CASCADE,
  CONSTRAINT `komentar_ibfk_2` FOREIGN KEY (`id_lokacije`) REFERENCES `lokacija` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `korisnik`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `korisnik` (
  `id` int NOT NULL AUTO_INCREMENT,
  `uloga` enum('ribolovac','admin','autor') NOT NULL DEFAULT 'ribolovac',
  `ime` varchar(45) NOT NULL,
  `prezime` varchar(45) NOT NULL,
  `email` varchar(100) NOT NULL,
  `lozinka` varchar(500) NOT NULL,
  `pol` enum('musko','zensko','nesto_drugo') NOT NULL,
  `drzava` varchar(45) NOT NULL,
  `ulica` varchar(100) NOT NULL,
  `broj` varchar(20) NOT NULL,
  `profilna_slika_url` varchar(500) DEFAULT NULL,
  `datum_pridruzivanja` datetime NOT NULL DEFAULT (now()),
  `datum_rodjenja` date NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `email` (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `lokacija`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `lokacija` (
  `id` int NOT NULL AUTO_INCREMENT,
  `naziv` varchar(100) NOT NULL,
  `geo_sirina` decimal(8,6) NOT NULL,
  `geo_duzina` decimal(9,6) NOT NULL,
  `tip_vode` enum('reka','jezero','more','kanal','sljuncara') NOT NULL,
  `preporucena_sezona` enum('prolece','leto','jesen','zima','cela_godina') NOT NULL,
  `doba_dana` enum('jutro','dan','vece','noc') NOT NULL,
  `oprema_i_mamci` text NOT NULL,
  `koraci_tehnika` text,
  `slika_lokacije_url` varchar(500) DEFAULT NULL,
  `tezina_ribolova` enum('pocetnik','srednji','napredni') NOT NULL,
  `broj_ribolovaca` int NOT NULL,
  `datum_objavljivanja` datetime NOT NULL DEFAULT (now()),
  `preporuceno_trajanje_izleta_u_satima` int NOT NULL,
  `id_korisnika_objave` int NOT NULL,
  PRIMARY KEY (`id`),
  KEY `id_korisnika_objave` (`id_korisnika_objave`),
  CONSTRAINT `lokacija_ibfk_1` FOREIGN KEY (`id_korisnika_objave`) REFERENCES `korisnik` (`id`) ON DELETE CASCADE,
  CONSTRAINT `ck_lokacija_broj_ribolovaca` CHECK ((`broj_ribolovaca` > 0)),
  CONSTRAINT `ck_lokacija_geo_duzina` CHECK (((`geo_duzina` >= -(180)) and (`geo_duzina` <= 180))),
  CONSTRAINT `ck_lokacija_geo_sirina` CHECK (((`geo_sirina` >= -(90)) and (`geo_sirina` <= 90))),
  CONSTRAINT `ck_lokacija_trajanje_izleta` CHECK ((`preporuceno_trajanje_izleta_u_satima` > 0))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `ocena`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `ocena` (
  `id` int NOT NULL AUTO_INCREMENT,
  `vrednost` int NOT NULL,
  `id_korisnika` int NOT NULL,
  `id_lokacije` int NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_ocena_korisnik_lokacija` (`id_korisnika`,`id_lokacije`),
  KEY `id_lokacije` (`id_lokacije`),
  CONSTRAINT `ocena_ibfk_1` FOREIGN KEY (`id_korisnika`) REFERENCES `korisnik` (`id`) ON DELETE CASCADE,
  CONSTRAINT `ocena_ibfk_2` FOREIGN KEY (`id_lokacije`) REFERENCES `lokacija` (`id`) ON DELETE CASCADE,
  CONSTRAINT `ck_ocena_vrednost` CHECK (((`vrednost` >= 1) and (`vrednost` <= 5)))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `omiljena`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `omiljena` (
  `id` int NOT NULL AUTO_INCREMENT,
  `id_korisnika` int NOT NULL,
  `id_lokacije` int NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_omiljena_korisnik_lokacija` (`id_korisnika`,`id_lokacije`),
  KEY `id_lokacije` (`id_lokacije`),
  CONSTRAINT `omiljena_ibfk_1` FOREIGN KEY (`id_korisnika`) REFERENCES `korisnik` (`id`) ON DELETE CASCADE,
  CONSTRAINT `omiljena_ibfk_2` FOREIGN KEY (`id_lokacije`) REFERENCES `lokacija` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `oznaka`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `oznaka` (
  `id` int NOT NULL AUTO_INCREMENT,
  `vrsta` varchar(45) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `vrsta` (`vrsta`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `pracenje`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `pracenje` (
  `id` int NOT NULL AUTO_INCREMENT,
  `id_korisnika` int NOT NULL,
  `id_lokacije` int NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_pracenje_korisnik_lokacija` (`id_korisnika`,`id_lokacije`),
  KEY `id_lokacije` (`id_lokacije`),
  CONSTRAINT `pracenje_ibfk_1` FOREIGN KEY (`id_korisnika`) REFERENCES `korisnik` (`id`) ON DELETE CASCADE,
  CONSTRAINT `pracenje_ibfk_2` FOREIGN KEY (`id_lokacije`) REFERENCES `lokacija` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `pripada_lokaciji`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `pripada_lokaciji` (
  `id` int NOT NULL AUTO_INCREMENT,
  `id_ribe` int NOT NULL,
  `id_lokacije` int NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_pripada_lokaciji_riba_lokacija` (`id_ribe`,`id_lokacije`),
  KEY `id_lokacije` (`id_lokacije`),
  CONSTRAINT `pripada_lokaciji_ibfk_1` FOREIGN KEY (`id_lokacije`) REFERENCES `lokacija` (`id`) ON DELETE CASCADE,
  CONSTRAINT `pripada_lokaciji_ibfk_2` FOREIGN KEY (`id_ribe`) REFERENCES `riba` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `riba`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `riba` (
  `id` int NOT NULL AUTO_INCREMENT,
  `vrsta` varchar(100) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `vrsta` (`vrsta`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Table structure for table `zahtev_za_ulogu`
--

/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `zahtev_za_ulogu` (
  `id` int NOT NULL AUTO_INCREMENT,
  `zahtev_status` enum('na_cekanju','odobren','odbijen') NOT NULL DEFAULT 'na_cekanju',
  `razlog_odbijanja` text,
  `datum_slanja` datetime NOT NULL DEFAULT (now()),
  `id_korisnika` int NOT NULL,
  `id_admina` int DEFAULT NULL,
  `datum_odluke` datetime DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `id_admina` (`id_admina`),
  KEY `id_korisnika` (`id_korisnika`),
  CONSTRAINT `zahtev_za_ulogu_ibfk_1` FOREIGN KEY (`id_admina`) REFERENCES `korisnik` (`id`) ON DELETE SET NULL,
  CONSTRAINT `zahtev_za_ulogu_ibfk_2` FOREIGN KEY (`id_korisnika`) REFERENCES `korisnik` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed
