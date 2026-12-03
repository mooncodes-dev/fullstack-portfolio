import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 공예 도전 블로그 플랫폼",
  description: "여러 사람의 공예 도전 글을 한곳에 모으고, 공예 이름으로 글을 검색할 수 있다. 관리자가 글을 검수하고 회원을 관리할 수 있다. 회원가입과 로그인으로 회원을 구분한다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
