import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "태안 안면도 여행 페이지",
  description: "태안 안면도의 해변과 여행 코스를 기록하고, 장소 이름으로 검색할 수 있다. 관리자가 기록을 검수하고 여행자를 관리할 수 있다. 회원가입과 로그인으로 여행자를 구분한다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
