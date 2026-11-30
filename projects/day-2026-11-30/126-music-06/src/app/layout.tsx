import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "영화 OST 추천 사이트",
  description: "영화 OST 명곡을 추천하고, 영화 제목으로 곡을 검색할 수 있다. 회원가입과 로그인으로 나만의 OST 목록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
