import sys, os, tempfile, unittest, io, zipfile, csv, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend import db, parser, conflicts, diff_engine, compliance, exporter, sample_data


class TempDBTestCase(unittest.TestCase):
    """임시 DB를 사용하는 테스트 공통 기반."""

    def setUp(self):
        """임시 DB를 초기화한다."""
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmp.name, "test.db")
        db.init_db(self.db_path)
        self.conn = db.connect(self.db_path)

    def tearDown(self):
        """연결과 임시 디렉터리를 정리한다."""
        self.conn.close()
        self._tmp.cleanup()

    def make_document(self, title="개인정보처리방침", raw_text="제1조 (목적)\n개인정보 처리 목적을 명시합니다."):
        """문서 한 건을 생성한다."""
        return db.create_document(self.conn, {
            "title": title,
            "doc_type": "privacy_policy",
            "raw_text": raw_text,
            "status": "active",
        })


class TestParserBasic(unittest.TestCase):
    """파서 기본 함수를 검증한다."""

    def test_normalize_text_crlf_and_trailing_spaces(self):
        """CRLF와 행 끝 공백을 정규화한다."""
        self.assertEqual(parser.normalize_text("가  \r\n나\t\r다"), "가\n나\n다")

    def test_normalize_text_collapses_blank_lines(self):
        """연속 빈줄을 최대 두 줄로 축소한다."""
        self.assertEqual(parser.normalize_text("가\n\n\n\n\n나"), "가\n\n\n나")

    def test_decode_text_utf8_bom(self):
        """UTF-8 BOM 바이트를 디코딩한다."""
        self.assertEqual(parser.decode_text("개인정보".encode("utf-8-sig")), "개인정보")

    def test_decode_text_cp949(self):
        """CP949 바이트를 디코딩한다."""
        self.assertEqual(parser.decode_text("개인정보".encode("cp949")), "개인정보")

    def test_detect_format_by_filename(self):
        """확장자로 형식을 판정한다."""
        self.assertEqual(parser.detect_format("a.csv", "제목,본문"), "csv")
        self.assertEqual(parser.detect_format("a.md", "본문"), "markdown")
        self.assertEqual(parser.detect_format("a.txt", "본문"), "text")

    def test_detect_format_by_content(self):
        """내용으로 CSV와 Markdown을 판정한다."""
        self.assertEqual(parser.detect_format("", "제목,본문\n가,나"), "csv")
        self.assertEqual(parser.detect_format("", "# 제목\n본문"), "markdown")

    def test_period_to_months_years(self):
        """년을 개월로 변환한다."""
        self.assertEqual(parser.period_to_months("3년"), 36)

    def test_period_to_months_months(self):
        """개월을 그대로 반환한다."""
        self.assertEqual(parser.period_to_months("6개월"), 6)

    def test_period_to_months_days(self):
        """30일을 1개월로 변환한다."""
        self.assertEqual(parser.period_to_months("30일"), 1)

    def test_period_to_months_year_and_month(self):
        """년과 개월을 합산한다."""
        self.assertEqual(parser.period_to_months("1년 6개월"), 18)

    def test_period_to_months_weeks(self):
        """2주를 1개월로 변환한다."""
        self.assertEqual(parser.period_to_months("2주"), 1)

    def test_period_to_months_vague(self):
        """모호한 기간은 None을 반환한다."""
        self.assertIsNone(parser.period_to_months("상당한 기간"))
        self.assertIsNone(parser.period_to_months("기간 없음"))


class TestSplitClauses(unittest.TestCase):
    """조항 분할을 검증한다."""

    def test_split_clauses_article_heading(self):
        """제N조 헤딩으로 분할한다."""
        clauses = parser.split_clauses("# 방침\n\n제1조 (목적)\n처리 목적입니다.\n\n제2조 (항목)\n수집 항목입니다.")
        self.assertEqual([c["clause_key"] for c in clauses], ["제1조", "제2조"])
        self.assertEqual(clauses[0]["heading"], "목적")
        self.assertEqual(clauses[0]["article_no"], 1)

    def test_split_clauses_sub_article(self):
        """제N조의M 헤딩을 파싱한다."""
        clauses = parser.split_clauses("제3조의2 (세부)\n본문입니다.")
        self.assertEqual(clauses[0]["clause_key"], "제3조의2")
        self.assertEqual(clauses[0]["clause_no"], "제3조의2")
        self.assertEqual(clauses[0]["article_no"], 3)

    def test_split_clauses_english_article(self):
        """Article N 헤딩을 파싱한다."""
        clauses = parser.split_clauses("Article 3 (Purpose)\nBody text here.")
        self.assertEqual(clauses[0]["clause_key"], "Article 3")
        self.assertEqual(clauses[0]["heading"], "Purpose")

    def test_split_clauses_paragraph_fallback(self):
        """헤딩이 없으면 문단으로 분할한다."""
        clauses = parser.split_clauses("첫 문단입니다.\n\n둘째 문단입니다.")
        self.assertEqual([c["clause_key"] for c in clauses], ["문단 1", "문단 2"])
        self.assertEqual([c["order_index"] for c in clauses], [0, 1])

    def test_split_clauses_preamble(self):
        """조항 앞 전문을 별도 조항으로 만든다."""
        clauses = parser.split_clauses("이 문서는 안내문입니다.\n\n제1조 (목적)\n본문입니다.")
        self.assertEqual(clauses[0]["clause_key"], "전문")
        self.assertEqual(clauses[1]["clause_key"], "제1조")

    def test_split_clauses_keys_category_word_count(self):
        """조항 키와 카테고리, 단어 수를 확인한다."""
        clauses = parser.split_clauses("제1조 (수집 항목)\n이름 이메일 주소")
        clause = clauses[0]
        for key in ("clause_key", "clause_no", "article_no", "heading", "body", "order_index", "category", "word_count"):
            self.assertIn(key, clause)
        self.assertEqual(clause["category"], "collection")
        self.assertEqual(clause["word_count"], 3)

    def test_parse_article_heading_none(self):
        """조항 제목이 아닌 줄은 None이다."""
        self.assertIsNone(parser.parse_article_heading("일반 문장입니다."))


class TestClassifyAndInfer(unittest.TestCase):
    """카테고리 분류와 문서 유형 추론을 검증한다."""

    def test_classify_clause_categories(self):
        """대표 문장으로 카테고리를 분류한다."""
        cases = [
            ("수집 항목", "이름을 수집합니다.", "collection"),
            ("처리 목적", "서비스 제공을 위해 이용합니다.", "use"),
            ("제3자 제공", "제3자에게 제공합니다.", "provision"),
            ("처리 위탁", "수탁자에게 위탁합니다.", "outsourcing"),
            ("국외 이전", "개인정보를 국외 이전합니다.", "overseas"),
            ("파기 절차", "기간 경과 후 파기합니다.", "destruction"),
            ("정보주체의 권리", "열람과 정정을 요청할 수 있습니다.", "rights"),
            ("안전성 확보", "암호화와 접근 통제를 적용합니다.", "security"),
            ("보호책임자", "보호책임자를 지정합니다.", "officer"),
            ("고충처리", "연락처로 문의할 수 있습니다.", "contact"),
        ]
        for heading, body, expected in cases:
            with self.subTest(expected=expected):
                self.assertEqual(parser.classify_clause(heading, body), expected)

    def test_classify_clause_other(self):
        """키워드가 없으면 기타로 분류한다."""
        self.assertEqual(parser.classify_clause("일반", "특별한 내용이 없습니다."), "other")

    def test_infer_doc_type(self):
        """제목으로 문서 유형을 추론한다."""
        self.assertEqual(parser.infer_doc_type("개인정보처리방침"), "privacy_policy")
        self.assertEqual(parser.infer_doc_type("서비스 이용약관"), "terms")
        self.assertEqual(parser.infer_doc_type("내부 보안규정"), "security_policy")
        self.assertEqual(parser.infer_doc_type("위탁·국외이전 명세서"), "transfer_statement")
        self.assertEqual(parser.infer_doc_type("기타 문서"), "other")


class TestExtractFacts(unittest.TestCase):
    """사실 추출을 검증한다."""

    def facts_by_type(self, text):
        """사실 유형별 값 목록을 반환한다."""
        result = {}
        for fact in parser.extract_facts(text):
            result.setdefault(fact["fact_type"], []).append(fact["value"])
        return result

    def test_extract_facts_retention(self):
        """보유기간 사실을 추출한다."""
        facts = self.facts_by_type("제1조 (보유기간)\n개인정보 보유기간은 3년입니다.")
        self.assertIn("3년", facts.get("retention", []))

    def test_extract_facts_third_party_none(self):
        """제3자 제공 부정 사실을 추출한다."""
        facts = self.facts_by_type("제1조 (제공)\n회사는 개인정보를 제3자에게 제공하지 않습니다.")
        self.assertEqual(facts.get("third_party"), ["none"])

    def test_extract_facts_third_party_provided(self):
        """제3자 제공 긍정 사실을 추출한다."""
        facts = self.facts_by_type("제1조 (제공)\n회사는 개인정보를 제3자에게 제공합니다.")
        self.assertEqual(facts.get("third_party"), ["provided"])

    def test_extract_facts_overseas_and_outsourcing(self):
        """국외이전과 위탁 사실을 추출한다."""
        facts = self.facts_by_type(
            "제1조 (이전)\n개인정보를 국외 이전합니다.\n\n제2조 (위탁)\n처리 업무를 수탁자에게 위탁합니다."
        )
        self.assertIn("present", facts.get("overseas", []))
        self.assertIn("present", facts.get("outsourcing", []))

    def test_extract_facts_destruction(self):
        """파기 사실을 추출한다."""
        facts = self.facts_by_type("제1조 (파기)\n보유기간 경과 후 복구 불가능한 방법으로 즉시 파기합니다.")
        self.assertTrue(facts.get("destruction"))

    def test_extract_facts_no_destruction_without_keyword(self):
        """파기 문장이 없으면 파기 사실이 없다."""
        facts = self.facts_by_type("제1조 (목적)\n개인정보 처리 목적을 명시합니다.")
        self.assertNotIn("destruction", facts)

    def test_extract_facts_officer_and_contact(self):
        """보호책임자와 연락처 사실을 추출한다."""
        facts = self.facts_by_type(
            "제1조 (책임자)\n개인정보 보호책임자는 정보보호팀장입니다. 연락처: 개인정보팀 1588-0000."
        )
        self.assertTrue(facts.get("officer"))
        self.assertTrue(any("1588-0000" in value for value in facts.get("contact", [])))

    def test_extract_facts_vague_and_security(self):
        """모호 표현과 보안 조치 사실을 추출한다."""
        facts = self.facts_by_type(
            "제1조 (보안)\n상당한 기간 동안 접근 통제와 암호화를 적용하고 접속기록을 보관합니다."
        )
        self.assertIn("상당한 기간", facts.get("vague", []))
        self.assertIn("접근 통제", facts.get("security", []))
        self.assertIn("암호화", facts.get("security", []))

    def test_extract_facts_deduplicates(self):
        """같은 사실의 중복을 제거한다."""
        facts = parser.extract_facts("제1조 (보안)\n암호화를 적용합니다. 암호화를 적용합니다.")
        security = [f for f in facts if f["fact_type"] == "security" and f["value"] == "암호화"]
        self.assertEqual(len(security), 1)


class TestParseDocumentAndCsv(unittest.TestCase):
    """문서 파싱과 CSV 파싱을 검증한다."""

    def test_parse_document_metadata(self):
        """문서 메타데이터를 추출한다."""
        text = (
            "# 개인정보처리방침\n\n버전: 2.3\n시행일: 2026-12-01\n개정일: 2026-11-15\n\n"
            "제1조 (목적)\n개인정보 처리 목적을 명시합니다."
        )
        result = parser.parse_document("policy.md", text)
        doc = result["document"]
        self.assertEqual(doc["title"], "개인정보처리방침")
        self.assertEqual(doc["doc_type"], "privacy_policy")
        self.assertEqual(doc["version"], "v2.3")
        self.assertEqual(doc["effective_date"], "2026-12-01")
        self.assertEqual(doc["revision_date"], "2026-11-15")
        self.assertTrue(result["clauses"])
        self.assertIn("facts", result)

    def test_parse_document_meta_override(self):
        """명시 메타가 추출값보다 우선한다."""
        result = parser.parse_document(
            "policy.md", "# 제목\n\n제1조 (목적)\n본문입니다.",
            {"title": "지정 제목", "doc_type": "terms", "version": "9.9"},
        )
        self.assertEqual(result["document"]["title"], "지정 제목")
        self.assertEqual(result["document"]["doc_type"], "terms")
        self.assertEqual(result["document"]["version"], "9.9")

    def test_parse_documents_csv_ok_and_error(self):
        """CSV 정상 행과 제목 누락 오류를 반환한다."""
        text = "제목,유형,본문\n개인정보처리방침,privacy_policy,제1조 본문\n,terms,본문만 있음"
        rows, errors = parser.parse_documents_csv(text)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["title"], "개인정보처리방침")
        self.assertTrue(any("제목 누락" in error for error in errors))

    def test_parse_documents_csv_missing_header(self):
        """필수 헤더가 없으면 오류를 반환한다."""
        rows, errors = parser.parse_documents_csv("이름,값\n가,나")
        self.assertEqual(rows, [])
        self.assertTrue(errors)


class TestDiffEnginePure(unittest.TestCase):
    """diff 순수 함수를 검증한다."""

    def test_unified_diff_no_change(self):
        """변경이 없으면 빈 diff를 반환한다."""
        self.assertEqual(diff_engine.unified_diff("같은 줄", "같은 줄"), "")

    def test_unified_diff_add_remove(self):
        """추가 줄과 삭제 줄을 구분한다."""
        diff = diff_engine.unified_diff("첫 줄\n둘째 줄", "첫 줄\n셋째 줄")
        self.assertIn("-둘째 줄", diff)
        self.assertIn("+셋째 줄", diff)

    def test_word_diff_ops(self):
        """단어 diff 연산 종류를 확인한다."""
        ops = diff_engine.word_diff("개인정보 보유기간 3년", "개인정보 보유기간 5년")
        self.assertTrue(all(op["op"] in ("equal", "insert", "delete", "replace") for op in ops))
        self.assertTrue(all({"op", "old", "new"} <= set(op) for op in ops))

    def test_diff_stats_values(self):
        """diff 통계 키와 범위를 확인한다."""
        stats = diff_engine.diff_stats("첫 줄\n둘째 줄", "첫 줄\n셋째 줄")
        self.assertEqual(stats["added_lines"], 1)
        self.assertEqual(stats["removed_lines"], 1)
        self.assertGreaterEqual(stats["similarity"], 0.0)
        self.assertLessEqual(stats["similarity"], 100.0)

    def test_build_diff_keys(self):
        """build_diff 결과 키를 확인한다."""
        result = diff_engine.build_diff("가", "나")
        self.assertEqual(set(result), {"unified", "ops", "stats"})


class TestDiffEngineDB(TempDBTestCase):
    """개정안 생성과 상태 전이를 검증한다."""

    def make_amendment(self):
        """문서·조항·개정안을 생성한다."""
        doc_id = self.make_document()
        db.replace_clauses(self.conn, doc_id, [{
            "clause_key": "제1조", "clause_no": "제1조", "article_no": 1,
            "heading": "목적", "body": "기존 본문입니다.", "order_index": 0,
            "category": "use", "word_count": 2,
        }])
        clause_id = db.list_clauses(self.conn, document_id=doc_id)[0]["id"]
        detail = diff_engine.create_amendment(self.conn, {
            "document_id": doc_id,
            "clause_id": clause_id,
            "title": "본문 보완",
            "original_text": "기존 본문입니다.",
            "proposed_text": "개정 본문입니다.",
        })
        return doc_id, clause_id, detail

    def test_create_and_get_amendment_detail(self):
        """개정안 생성과 상세 조회를 확인한다."""
        _doc_id, _clause_id, detail = self.make_amendment()
        self.assertEqual(detail["status"], "draft")
        self.assertIn("diff", detail)
        self.assertIn("events", detail)
        fetched = diff_engine.get_amendment_detail(self.conn, detail["id"])
        self.assertEqual(fetched["id"], detail["id"])

    def test_update_amendment_draft(self):
        """초안 개정안을 수정한다."""
        _doc_id, _clause_id, detail = self.make_amendment()
        updated = diff_engine.update_amendment(self.conn, detail["id"], {"title": "수정 제목"})
        self.assertEqual(updated["title"], "수정 제목")

    def test_transition_full_flow_applies_clause(self):
        """정상 전이와 적용 시 조항 갱신을 확인한다."""
        _doc_id, clause_id, detail = self.make_amendment()
        amendment_id = detail["id"]
        self.assertEqual(diff_engine.transition_amendment(self.conn, amendment_id, "proposed")["status"], "proposed")
        self.assertEqual(diff_engine.transition_amendment(self.conn, amendment_id, "approved")["status"], "approved")
        self.assertEqual(diff_engine.transition_amendment(self.conn, amendment_id, "applied")["status"], "applied")
        self.assertEqual(db.get_clause(self.conn, clause_id)["body"], "개정 본문입니다.")

    def test_transition_invalid_raises(self):
        """잘못된 전이는 ValueError를 발생시킨다."""
        _doc_id, _clause_id, detail = self.make_amendment()
        with self.assertRaises(ValueError):
            diff_engine.transition_amendment(self.conn, detail["id"], "applied")

    def test_update_applied_raises(self):
        """적용된 개정안 편집은 ValueError를 발생시킨다."""
        _doc_id, _clause_id, detail = self.make_amendment()
        amendment_id = detail["id"]
        diff_engine.transition_amendment(self.conn, amendment_id, "proposed")
        diff_engine.transition_amendment(self.conn, amendment_id, "approved")
        diff_engine.transition_amendment(self.conn, amendment_id, "applied")
        with self.assertRaises(ValueError):
            diff_engine.update_amendment(self.conn, amendment_id, {"title": "변경"})


class TestCompliance(TempDBTestCase):
    """컴플라이언스 체크리스트를 검증한다."""

    def test_grade_of_boundaries(self):
        """점수 등급 경계값을 확인한다."""
        self.assertEqual(compliance.grade_of(90), "A")
        self.assertEqual(compliance.grade_of(80), "B")
        self.assertEqual(compliance.grade_of(70), "C")
        self.assertEqual(compliance.grade_of(60), "D")
        self.assertEqual(compliance.grade_of(59.9), "F")

    def test_checklist_items_twenty(self):
        """체크리스트 20항목과 코드를 확인한다."""
        self.assertEqual(len(compliance.CHECKLIST_ITEMS), 20)
        codes = [item["item_code"] for item in compliance.CHECKLIST_ITEMS]
        self.assertEqual(codes, [f"PIPA-{i:02d}" for i in range(1, 21)])
        self.assertTrue(all(item["weight"] == 5.0 for item in compliance.CHECKLIST_ITEMS))

    def test_seed_checklist_twenty(self):
        """체크리스트 시드 20건을 확인한다."""
        self.assertEqual(compliance.seed_checklist(self.conn), 20)
        self.assertEqual(len(db.list_checklist(self.conn)), 20)
        self.assertEqual(compliance.seed_checklist(self.conn), 0)

    def test_summary_initial(self):
        """초기 요약 상태를 확인한다."""
        compliance.seed_checklist(self.conn)
        summary = compliance.summary(self.conn)
        self.assertEqual(summary["total"], 20)
        self.assertEqual(summary["not_assessed"], 20)
        self.assertEqual(summary["score"], 0.0)
        self.assertEqual(summary["coverage"], 0.0)
        self.assertEqual(summary["grade"], "F")


class TestExporter(unittest.TestCase):
    """내보내기 유틸리티를 검증한다."""

    def test_csv_safe_formula_prefixes(self):
        """수식 시작 문자를 방어한다."""
        for value in ("=1+1", "+1", "-1", "@cmd", "\tcmd", "|cmd"):
            with self.subTest(value=value):
                self.assertTrue(exporter.csv_safe(value).startswith("'"))

    def test_csv_safe_leading_space_bypass(self):
        """선행 공백 우회를 방어한다."""
        self.assertEqual(exporter.csv_safe("  =1+1"), "'=1+1")
        self.assertEqual(exporter.csv_safe(None), "")
        self.assertEqual(exporter.csv_safe("일반 값"), "일반 값")

    def test_to_csv_bom_crlf_header(self):
        """CSV BOM과 CRLF, 헤더를 확인한다."""
        data = exporter.to_csv(["제목", "값"], [["가", "=1+1"]])
        self.assertTrue(data.startswith(b"\xef\xbb\xbf"))
        text = data.decode("utf-8-sig")
        self.assertIn("\r\n", text)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(rows[0], ["제목", "값"])
        self.assertEqual(rows[1][1], "'=1+1")

    def test_xlsx_bytes_six_sheets(self):
        """XLSX ZIP과 6시트를 확인한다."""
        sheets = [
            {"name": f"시트{i}", "headers": ["제목", "값"], "rows": [["항목", i]]}
            for i in range(1, 7)
        ]
        data = exporter.xlsx_bytes(sheets)
        self.assertTrue(data.startswith(b"PK"))
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            self.assertIsNone(zf.testzip())
            names = zf.namelist()
            sheet_files = [n for n in names if n.startswith("xl/worksheets/sheet")]
            self.assertEqual(len(sheet_files), 6)
            workbook = zf.read("xl/workbook.xml").decode("utf-8")
            self.assertIn("시트1", workbook)
            sheet_xml = zf.read("xl/worksheets/sheet1.xml").decode("utf-8")
            self.assertIn("항목", sheet_xml)
            self.assertIn("<v>1</v>", sheet_xml)

    def test_xlsx_safe_text_control_and_limit(self):
        """제어문자 제거와 길이 제한을 확인한다."""
        self.assertEqual(exporter.xlsx_safe_text("가\x00\x01나"), "가나")
        self.assertEqual(len(exporter.xlsx_safe_text("가" * 40000)), 32767)
        self.assertEqual(exporter.xlsx_safe_text(None), "")


class TestDB(TempDBTestCase):
    """DB CRUD와 채번을 검증한다."""

    def test_init_db_idempotent(self):
        """init_db를 반복 호출해도 안전하다."""
        db.init_db(self.db_path)
        db.init_db(self.db_path)
        self.assertEqual(db.count_rows(self.conn, "documents"), 0)

    def test_create_document_auto_code(self):
        """문서 자동 채번 DOC-001을 확인한다."""
        doc_id = self.make_document()
        doc = db.get_document(self.conn, doc_id)
        self.assertEqual(doc["doc_code"], "DOC-001")
        second_id = self.make_document(title="이용약관")
        self.assertEqual(db.get_document(self.conn, second_id)["doc_code"], "DOC-002")

    def test_replace_and_list_clauses(self):
        """조항 교체와 조회를 확인한다."""
        doc_id = self.make_document()
        count = db.replace_clauses(self.conn, doc_id, [
            {"clause_key": "제1조", "clause_no": "제1조", "article_no": 1,
             "heading": "목적", "body": "처리 목적입니다.", "order_index": 0,
             "category": "use", "word_count": 2},
            {"clause_key": "제2조", "clause_no": "제2조", "article_no": 2,
             "heading": "항목", "body": "수집 항목입니다.", "order_index": 1,
             "category": "collection", "word_count": 2},
        ])
        self.assertEqual(count, 2)
        clauses = db.list_clauses(self.conn, document_id=doc_id)
        self.assertEqual([c["clause_key"] for c in clauses], ["제1조", "제2조"])
        filtered = db.list_clauses(self.conn, document_id=doc_id, category="collection")
        self.assertEqual(len(filtered), 1)

    def test_update_clause_text(self):
        """조항 본문 갱신을 확인한다."""
        doc_id = self.make_document()
        db.replace_clauses(self.conn, doc_id, [{
            "clause_key": "제1조", "clause_no": "제1조", "article_no": 1,
            "heading": "목적", "body": "기존 본문", "order_index": 0,
            "category": "use", "word_count": 2,
        }])
        clause_id = db.list_clauses(self.conn, document_id=doc_id)[0]["id"]
        updated = db.update_clause_text(self.conn, clause_id, "새 본문 내용입니다")
        self.assertEqual(updated["body"], "새 본문 내용입니다")
        self.assertEqual(updated["word_count"], 3)

    def test_replace_facts(self):
        """사실 교체와 조회를 확인한다."""
        doc_id = self.make_document()
        count = db.replace_facts(self.conn, doc_id, [
            {"fact_type": "retention", "value": "3년", "clause_key": "제1조", "snippet": "보유기간은 3년입니다."},
        ])
        self.assertEqual(count, 1)
        facts = db.list_facts(self.conn, document_id=doc_id, fact_type="retention")
        self.assertEqual(facts[0]["value"], "3년")

    def test_update_finding_status_and_invalid(self):
        """finding 상태 변경과 잘못된 상태를 확인한다."""
        db.replace_auto_findings(self.conn, [{
            "rule_code": "RET-001", "severity": "HIGH", "title": "보유기간 불일치",
            "description": "설명", "recommendation": "권고",
        }])
        finding = db.list_findings(self.conn)[0]
        updated = db.update_finding_status(self.conn, finding["id"], "resolved", "처리 완료")
        self.assertEqual(updated["status"], "resolved")
        with self.assertRaises(ValueError):
            db.update_finding_status(self.conn, finding["id"], "unknown")

    def test_create_amendment_auto_code(self):
        """개정안 자동 채번 AMD-001을 확인한다."""
        doc_id = self.make_document()
        amendment_id = db.create_amendment(self.conn, {
            "document_id": doc_id, "title": "개정안",
            "original_text": "기존", "proposed_text": "개정",
        })
        self.assertEqual(db.get_amendment(self.conn, amendment_id)["amendment_code"], "AMD-001")

    def test_create_evidence_auto_code(self):
        """증빙 자동 채번 EV-001을 확인한다."""
        evidence_id = db.create_evidence(self.conn, {"title": "교육 기록"})
        self.assertEqual(db.get_evidence(self.conn, evidence_id)["evidence_code"], "EV-001")

    def test_audit_and_list_audit(self):
        """감사 로그 기록과 조회를 확인한다."""
        db.audit(self.conn, "test.action", "document", 1, "상세")
        rows = db.list_audit(self.conn, action="test.action")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["entity"], "document")

    def test_wipe_all(self):
        """wipe_all 후 데이터가 비는지 확인한다."""
        self.make_document()
        db.wipe_all(self.conn)
        self.assertEqual(db.count_rows(self.conn, "documents"), 0)
        self.assertEqual(db.count_rows(self.conn, "audit_log"), 0)

    def test_count_rows_invalid_table(self):
        """허용되지 않은 테이블은 ValueError를 발생시킨다."""
        with self.assertRaises(ValueError):
            db.count_rows(self.conn, "users")

    def test_settings_roundtrip(self):
        """설정 저장과 조회를 확인한다."""
        db.set_setting(self.conn, "company_name", "예시 회사")
        self.assertEqual(db.get_setting(self.conn, "company_name"), "예시 회사")
        self.assertEqual(db.all_settings(self.conn)["company_name"], "예시 회사")

    def test_delete_document_cascades_clauses(self):
        """문서 삭제 시 조항이 함께 삭제되는지 확인한다."""
        doc_id = self.make_document()
        db.replace_clauses(self.conn, doc_id, [{
            "clause_key": "제1조", "clause_no": "제1조", "article_no": 1,
            "heading": "목적", "body": "본문", "order_index": 0,
            "category": "use", "word_count": 1,
        }])
        self.assertTrue(db.delete_document(self.conn, doc_id))
        self.assertEqual(db.list_clauses(self.conn, document_id=doc_id), [])
        self.assertFalse(db.delete_document(self.conn, doc_id))


if __name__ == "__main__":
    unittest.main()
