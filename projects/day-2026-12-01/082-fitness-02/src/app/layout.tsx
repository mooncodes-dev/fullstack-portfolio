import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "스노보드 연습 기록 사이트",
  description: "스노보드 활강 기록과 기술을 공유하고, 슬로프 이름으로 기록을 검색할 수 있다. 회원가입과 로그인으로 나만의 스노보드 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
