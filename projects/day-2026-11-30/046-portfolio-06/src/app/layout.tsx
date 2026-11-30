import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "패션 코디 포트폴리오",
  description: "계절별 코디 사진과 스타일 팁을 올리고, 코디 사진을 파일로 업로드할 수 있다. 방문자가 코디에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
