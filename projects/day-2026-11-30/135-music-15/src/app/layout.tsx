import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "어쿠스틱 연주 공유 사이트",
  description: "어쿠스틱 기타 연주를 공유하고, 곡 이름으로 연주를 검색할 수 있다. 회원가입과 로그인으로 나만의 연주 목록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
