import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "은하수 여행 일지 사이트",
  description: "은하수 여행 일지와 관측지 정보를 공유하고, 관측지 이름으로 일지를 검색할 수 있다. 회원가입과 로그인으로 나만의 관측 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
