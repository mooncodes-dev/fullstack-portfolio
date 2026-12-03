import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "낚시 날씨 정보",
  description: "낚시 포인트별 날씨와 조황 정보를 제공하고, 포인트 이름으로 날씨를 검색할 수 있다. 회원가입과 로그인으로 나만의 조황 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
