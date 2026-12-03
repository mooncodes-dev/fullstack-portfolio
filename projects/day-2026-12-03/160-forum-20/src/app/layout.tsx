import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "빈티지 수집 포럼 사이트",
  description: "여러 수집가의 빈티지 수집 정보를 한곳에 모으고, 수집품 이름으로 게시글을 검색할 수 있다. 관리자가 게시글을 검수하고 회원을 관리할 수 있다. 회원가입과 로그인으로 회원을 구분한",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
