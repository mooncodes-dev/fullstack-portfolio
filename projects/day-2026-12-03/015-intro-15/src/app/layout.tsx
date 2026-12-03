import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "건축가의 자기소개 페이지",
  description: "건축가 작업과 설계한 건물을 소개하고, 건물 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 설계 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
